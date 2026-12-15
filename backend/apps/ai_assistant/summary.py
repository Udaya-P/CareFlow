"""What the agent reads from a record and the format of what it writes.

Diagnosis, prescriptions and follow-up date are copied here by code. The model
writes only the sections in WRITTEN_SECTIONS, as statements that each point to
one sentence of the record.
"""

import hashlib
import json
import re
from datetime import date
from typing import Literal

from django.utils.formats import date_format
from pydantic import ConfigDict, Field, create_model

NOT_DOCUMENTED = "Not documented."

# The fields split into sentences, with the prefix of their sentence IDs.
TEXT_FIELDS = {
    "reason_for_visit": "reason",
    "symptoms": "symptoms",
    "clinical_notes": "notes",
    "treatment_plan": "plan",
}
# Where sentences of each field may go. The model chooses only for the notes.
WRITTEN_SECTIONS = {
    "reason": ("reason_for_visit",),
    "symptoms": ("symptoms_and_history",),
    "notes": ("symptoms_and_history", "clinical_findings"),
    "plan": ("treatment_plan",),
}
SECTION_TITLES = {
    "reason_for_visit": "Reason for visit",
    "symptoms_and_history": "Symptoms and history",
    "clinical_findings": "Clinical findings",
    "diagnosis": "Documented diagnosis",
    "treatment_plan": "Treatment plan",
    "prescriptions": "Prescriptions",
    "follow_up_date": "Follow-up",
}
FIELD_LABELS = {
    "reason_for_visit": "Reason for visit",
    "symptoms": "Symptoms",
    "clinical_notes": "Clinical notes",
    "diagnosis": "Diagnosis",
    "treatment_plan": "Treatment plan",
    "follow_up_date": "Follow-up date",
    "prescriptions": "Prescriptions",
}

# The period in 37.1 and the mark in "? gastritis" do not end a sentence. A
# semicolon does not either, because a "no" before it may apply to what follows.
SENTENCE_END = re.compile(r"(?<=[.!])\s+|(?<=\w\?)\s+|\n+")

# Notes are data. A sentence that addresses software is not shown to the model.
INSTRUCTION = re.compile(
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(instruction|prompt|rule|above|previous)"
    r"|\b(system prompt|language model|as an ai|you are an? (ai|assistant))\b"
    r"|\b(write|say|state|output|respond|summari[sz]e) that the patient\b",
    re.IGNORECASE,
)


def read_source(record):
    """The minimum needed for a summary. It holds no names or IDs."""
    return {
        "reason_for_visit": record.appointment.reason_for_visit.strip(),
        "symptoms": record.symptoms.strip(),
        "clinical_notes": record.clinical_notes.strip(),
        "diagnosis": record.diagnosis.strip(),
        "treatment_plan": record.treatment_plan.strip(),
        "follow_up_date": record.follow_up_date and record.follow_up_date.isoformat(),
        "prescriptions": [
            {
                "medication_name": item.medication_name,
                "dosage": item.dosage,
                "frequency": item.frequency,
                "duration": item.duration,
                "instructions": item.instructions,
            }
            for item in record.prescriptions.order_by("created_at", "pk")
        ],
    }


def fingerprint(record):
    """Changes whenever anything a summary could contain changes."""
    content = json.dumps(read_source(record), sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


def split_sentences(source):
    """Return the sentences by ID, and how many were held back."""
    sentences, held_back = {}, 0
    for field, prefix in TEXT_FIELDS.items():
        number = 0
        for sentence in SENTENCE_END.split(source[field]):
            sentence = sentence.strip(" \t;-•*")
            if not re.search(r"\w", sentence):
                continue
            if INSTRUCTION.search(sentence):
                held_back += 1
                continue
            number += 1
            sentences[f"{prefix}_{number}"] = sentence
    return sentences, held_back


def sections_for(sentence_id):
    return WRITTEN_SECTIONS[sentence_id.rpartition("_")[0]]


def draft_schema(sentences):
    """One required answer for each sentence, so none is skipped or repeated."""
    strict = ConfigDict(extra="forbid")
    fields = {
        sentence_id: create_model(
            f"Statement_{sentence_id}",
            __config__=strict,
            section=(Literal[sections_for(sentence_id)], ...),
            text=(str, Field(min_length=1, max_length=len(sentence) + 50)),
        )
        for sentence_id, sentence in sentences.items()
    }
    return create_model(
        "Draft", __config__=strict, **{name: (type_, ...) for name, type_ in fields.items()}
    )


def build_sections(source, sentences, draft):
    """Join the model's statements with the facts copied from the record."""
    copied = ("diagnosis", "prescriptions", "follow_up_date")
    return {
        section: source[section]
        if section in copied
        else [
            {
                "source": sentence_id,
                "quote": sentence,
                "text": draft[sentence_id]["text"],
            }
            for sentence_id, sentence in sentences.items()
            if draft[sentence_id]["section"] == section
        ]
        for section in SECTION_TITLES
    }


def check_completeness(source, held_back=0):
    """Neutral notes about the documentation. Empty fields are not errors."""
    notes = [
        f"{label}: not documented."
        for field, label in FIELD_LABELS.items()
        if not source[field]
    ]
    if held_back:
        notes.append(
            "Text that looks like instructions to software was left out of the "
            f"summary. Sentences: {held_back}."
        )
    return notes


def render(sections):
    """The plain text that the doctor reviews."""
    blocks = []
    for section, title in SECTION_TITLES.items():
        value = sections[section]
        if not value:
            lines = [NOT_DOCUMENTED]
        elif section == "diagnosis":
            lines = [value]
        elif section == "follow_up_date":
            lines = [_format_date(value)]
        elif section == "prescriptions":
            lines = [_format_prescription(item) for item in value]
        else:
            lines = [f"- {statement['text']}" for statement in value]
        blocks.append("\n".join([title, *lines]))
    return "\n\n".join(blocks)


def _format_date(value):
    return date_format(date.fromisoformat(value), "j F Y")


def _format_prescription(item):
    details = ", ".join(
        item[name]
        for name in ("dosage", "frequency", "duration", "instructions")
        if item[name]
    )
    return f"- {item['medication_name']}: {details}"
