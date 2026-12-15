# Clinical Documentation Agent

The agent turns one medical record into a draft summary for the doctor who wrote it. It checks which fields are documented, reorganizes the text into fixed sections, validates the result and saves a draft. The doctor then edits, approves or rejects it.

It does not diagnose, prescribe or give advice, and it never changes the medical record. Completing a consultation does not depend on it. Use it with fictional data only.

## Architecture

```mermaid
flowchart LR
    Browser -->|POST: generate| Django
    Django -->|pending summary| PG[(PostgreSQL)]
    Django -->|after commit: summary ID| Q[(Redis: ai queue)]
    Q --> Worker[AI worker]
    Worker --> Agent[LangGraph agent]
    Agent --> Adapter[OllamaAdapter]
    Adapter -->|this computer only| Ollama
    Worker -->|steps and draft| PG
    Worker -->|event without clinical data| Browser
    Browser -->|GET: load the summary| Django
```

| Part | File in [apps/ai_assistant](../backend/apps/ai_assistant) |
|---|---|
| Graph, prompts and limits | `agent.py` |
| `LLMAdapter`, `OllamaAdapter` and their errors | `adapters.py` |
| What is read, the output format and the fingerprint | `summary.py` |
| Checks on a draft | `validation.py` |
| Requests, background jobs, review and recovery | `services.py`, `tasks.py` |

[Design patterns](design-patterns.md#adapter) explains the adapter.

## Ollama and the model

The agent uses one model, `mistral:7b`, through [Ollama](https://ollama.com).

```bash
ollama pull mistral:7b   # 4.4 GB, only if it is missing
ollama list
```

On a Mac with an M4 chip and 16 GB of memory, the model used 5.5 GB while loaded and wrote about 20 tokens a second. It is unloaded two minutes after the last request. With 16 GB, close other large applications first, because macOS otherwise starts swapping to disk.

| Variable | Default | Purpose |
|---|---|---|
| `AI_ENABLED` | `False` | Turns the agent on |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Must be a local address, or `host.docker.internal` from [Docker](setup.md#ollama-with-docker) |
| `OLLAMA_MODEL` | `mistral:7b` | Must be a model that runs locally |
| `OLLAMA_TIMEOUT_SECONDS` | `180` | Limit for one request to the model |
| `AI_MAX_INPUT_LENGTH` | `3000` | Characters of text. Longer records are refused, never cut short. |
| `AI_MAX_AGENT_STEPS` | `14` | Limit for graph steps in one run |

There is no fallback to another model or provider.

## The graph

```mermaid
flowchart TD
    START([Start]) --> retrieve[retrieve<br>read the authorized record]
    retrieve --> inspect[inspect<br>find empty fields]
    inspect -->|too little or too long| STOP([Stop: no draft])
    inspect --> decide{decide<br>the model picks a tool}
    decide -->|generate_clinical_summary| generate[generate<br>the model writes]
    decide -->|request_human_review| STOP
    generate --> validate{validate<br>code checks the draft}
    validate -->|problems| decide
    validate -->|no problems| save[save the draft]
    save --> END([End])
```

| Decided by the model | Decided by code |
|---|---|
| Start, or stop for human review | Who may run the agent, and on which record |
| Try again, or stop for human review | Which tools are offered, and how many attempts are left |
| How each sentence is worded | Whether a draft is valid |
| Whether a note is history or a finding | Diagnosis, prescriptions and follow-up date |

This is a small, bounded agent. Every draft goes through validation, whatever the model chooses. If its tool choice is unusable, the run continues within the same limits.

### State

The state exists only during a run: the source fields, their sentences, observations, the draft, its problems, the number of attempts and the decision. The doctor and record are not in the state. They belong to the `Job` object, which the model cannot see or change. There is no long-term memory and no saved checkpoint.

### Tools

| Operation | Where | Access |
|---|---|---|
| Get the medical record | `Job.get_medical_record` | The one record of this job |
| Check completeness | `check_completeness` | Source fields only |
| Generate the summary | `LLMAdapter.generate_structured` | The sentences only |
| Validate the summary | `find_problems` | The draft and the sentences |
| Save the draft | `Job.save_draft_summary` | One controlled database update |

The model itself is offered two tools without arguments: `generate_clinical_summary` and `request_human_review`. It has no access to SQL, files, a shell or the web.

### When it stops

| Reason | `failure_code` |
|---|---|
| A valid draft is saved | None |
| Fewer than five words to summarize | `INSUFFICIENT` |
| Record longer than the limit | `TOO_LONG` |
| The model asks for human review | `NEEDS_REVIEW` |
| Three drafts fail validation: the first and two more | `VALIDATION_FAILED` |
| Ollama cannot be reached, after one retry | `LLM_UNAVAILABLE` |
| The model is not installed | `MODEL_MISSING` |
| A request, 5 minutes or 14 steps run out | `TIMEOUT` |
| The record changed during the run | `RECORD_CHANGED` |
| The doctor lost access | `NOT_AUTHORIZED` |
| No worker started within 30 minutes | `NOT_STARTED` |
| Anything unexpected | `INTERNAL` |

## Summary format

| Section | Written by |
|---|---|
| Reason for visit | Model |
| Symptoms and history | Model |
| Clinical findings | Model |
| Documented diagnosis | Copied by code |
| Treatment plan | Model |
| Prescriptions | Copied by code |
| Follow-up | Copied by code |

Empty sections say "Not documented". Observations are listed separately: empty fields, words that were left out, and text that looked like instructions to software. An empty field is not treated as an error.

Code splits the record into numbered sentences. The model must answer every sentence exactly once, in a Pydantic structure that Ollama enforces while writing. It therefore cannot skip a sentence or add one. Each statement is saved with the sentence it restates.

## Validation

Each statement is compared with its own sentence. It fails if it:

- uses a word, number or unit that the sentence does not
- changes the order of the words, which could swap left and right
- loses or adds a negation, such as "no" or "denies"
- loses or adds doubt, such as "possible", "suspected" or "?"
- leaves out a number, or more than half of the sentence
- is much longer than the sentence

Only failing sentences are written again, with a stricter prompt. The whole draft is then checked again.

> **Passing these checks does not mean that a summary is medically correct.** They compare words, not meaning, so the doctor must always review the draft.

## Privacy and security

- Clinical text stays on this computer. The adapter refuses other addresses and Ollama's cloud models, and ignores proxies and redirects.
- LangGraph includes LangSmith, which can upload prompts when an environment variable enables it. The agent turns it off for every run.
- Prompts contain no names, contact details or IDs. Names typed inside the notes cannot be recognized and are sent to the local model.
- **Prompt injection:** notes are marked as data. Sentences that look like instructions to software are not sent to the model at all. Anything that gets past this filter still cannot reach another record or skip validation.
- Logs contain summary IDs, results and times. They never contain notes, prompts, answers or summaries.
- Only the assigned doctor can reach summaries. Patients, receptionists and admins cannot, and Django Admin hides the text.

## Background jobs

```mermaid
sequenceDiagram
    participant D as Doctor
    participant A as Django
    participant P as PostgreSQL
    participant W as AI worker
    D->>A: Generate
    A->>P: Save a PENDING summary and a fingerprint of the record
    A-->>D: 202 Accepted
    A->>W: Summary ID, after the commit
    W->>P: Claim the job with one UPDATE
    W->>P: Check access and read the record
    Note over W: The model works. No transaction or lock is open.
    W->>P: Lock, check access, claim and fingerprint, save the draft
    W-->>D: documentation.completed
    D->>A: Load the summary
```

- **Separate queue:** summaries use the `ai` queue and their own worker, which runs one at a time. The notification worker reads only the default queue, so emails and reminders never wait for the model.
- **One job for each record:** a database constraint allows one active job. Another request returns 409.
- **Repeated delivery:** a job that is finished or claimed is ignored.
- **At most two runs** for each request, after a crash or when Ollama cannot be reached.

| Problem | Result |
|---|---|
| Redis is down when the doctor asks | The request succeeds and is queued by the next scan |
| A worker stops during a run | Another run can start after 10 minutes |
| No AI worker is running | Marked as failed after 30 minutes |

`recover_summaries` does this every 5 minutes. It uses the existing Beat process and the notification worker, so it also works when the AI worker is down.

## Review

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/medical-records/{id}/ai-summaries/` | All versions, newest first |
| POST | `/api/medical-records/{id}/ai-summaries/` | Generate a version. Returns 202. Limited to 30 an hour. |
| GET | `/api/ai-summaries/{id}/` | One version |
| PATCH | `/api/ai-summaries/{id}/` | Edit `summary_text` |
| POST | `/api/ai-summaries/{id}/approve/` | Approve |
| POST | `/api/ai-summaries/{id}/reject/` | Reject |

- Generating again adds a version. Earlier versions and reviews are kept.
- Only the newest generated draft can be edited or approved. Any generated draft can be rejected.
- Approved and rejected versions are read-only.
- **Changed records:** the fingerprint covers the record, the visit reason and the prescriptions. If any of them changes, the draft can no longer be edited or approved.
- `sections` keeps the agent's own output, and `summary_text` holds the doctor's final text.
- Summaries from `seed_demo` have no fingerprint, because no model wrote them. They can be read, and generated ones rejected, but not edited or approved. They are never sent to the model.

Approving and editing lock the appointment and then the summary. Changes to a record take the same appointment lock, so a record cannot change while its summary is being approved.

## What was tested with Mistral

| Records, all fictional | Validated drafts | Time |
|---|---|---|
| 10 written for testing, with negations, doubt, abbreviations and a prompt injection | 10 of 10 | 4–32 s, and 125 s for one of 2,400 characters |
| 13 from the demo data | 13 of 13, 7 of them after one correction | 13–22 s |
| One with two words | Refused, as intended | Immediate |

During development Mistral invented facts several times, such as "Injury occurred 2 days ago". Validation rejected them. These few examples show that the workflow runs. They do not measure medical accuracy.

## Known limitations

- The checks do not understand meaning. They can miss a wrong emphasis or a sentence placed in the wrong section. They can also reject a harmless synonym.
- Drafts stay close to the doctor's own words. The value is structure, observations and a reviewed copy, not a shorter retelling.
- Family history and habits are sometimes listed under clinical findings.
- The checks are written for English.
- Text with no clear sentence breaks is treated as one long sentence.
- Records over 3,000 characters must be summarized by hand. A higher limit may reach the time limit.
- Each AI worker writes one summary at a time, so requests wait in line.
- **Hosting:** a backend in the cloud cannot reach Ollama on your computer, and the adapter refuses remote addresses. Hosting a model is a separate decision that also affects privacy.
