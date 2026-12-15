import { useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
import Textarea from '../../components/forms/Textarea'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { reviewSummary, updateSummary } from '../../services/documentationService'
import type { AISummary } from '../../types/api'
import { formatDateTime } from '../../utils/dates'

const MAX_SUMMARY = 10000

const advice: Record<string, string> = {
  LLM_UNAVAILABLE: 'Check that Ollama is running, then generate again.',
  MODEL_MISSING: 'Ask your administrator to install the model in Ollama.',
  NOT_STARTED: 'Check that the AI worker is running, then generate again.',
  TOO_LONG: 'Write this summary yourself.',
  INSUFFICIENT: 'Add more to the record before generating again.',
  RECORD_CHANGED: 'Generate again to use the current record.',
  NEEDS_REVIEW: 'Check the record yourself. No draft was saved.',
  VALIDATION_FAILED: 'Review the record yourself. No draft was saved.',
}

interface Props {
  summary: AISummary
  number: number
  onChanged: () => Promise<void>
  onEditingChange?: (isEditing: boolean) => void
  onDirtyChange?: (isDirty: boolean) => void
}

export default function SummaryVersion({
  summary,
  number,
  onChanged,
  onEditingChange,
  onDirtyChange,
}: Props) {
  const { id, status, summary_text: text } = summary
  // The text being edited, or null.
  const [draft, setDraft] = useState<string | null>(null)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()
  const isEditing = draft !== null
  const isDirty = isEditing && draft !== text
  const isDraft = status === 'GENERATED'

  useEffect(() => {
    onEditingChange?.(isEditing)
    return () => onEditingChange?.(false)
  }, [isEditing, onEditingChange])
  useEffect(() => {
    onDirtyChange?.(isDirty)
    return () => onDirtyChange?.(false)
  }, [isDirty, onDirtyChange])

  const change = async (action: () => Promise<void>, message: string) => {
    const result = await run(action)
    if (!result) return
    if (result.ok) {
      setDraft(null)
      showToast(message)
    }
    // After a conflict this shows why, and keeps the text being edited.
    await onChanged()
  }

  return (
    <article aria-label={`Version ${number}`} className="space-y-4">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h3 className="font-semibold">Version {number}</h3>
        {summary.is_agent_output || status !== 'PENDING' ? (
          <StatusBadge status={status} />
        ) : (
          <span className="text-slate-600">Demo entry without text</span>
        )}
        <p className="text-sm text-slate-600">
          {summary.generated_at
            ? `${summary.model_name}, ${formatDateTime(summary.generated_at)}`
            : !summary.is_agent_output && 'Demo text, not written by an AI model'}
          {summary.reviewed_at && `. Reviewed ${formatDateTime(summary.reviewed_at)}`}
        </p>
      </header>

      {status === 'FAILED' && (
        <p className="text-slate-700">
          {summary.failure_reason ? `${summary.failure_reason}. ` : ''}
          {advice[summary.failure_code] ?? 'You can generate again.'}
        </p>
      )}
      {isDraft && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-amber-950">
          {summary.is_stale
            ? 'The record has changed since this draft was requested. Generate a new version.'
            : summary.is_agent_output
              ? 'Written by an AI model and not yet approved. It can contain mistakes, so compare it with the record before you approve it.'
              : summary.review_blocked}
        </p>
      )}

      {isEditing ? (
        <Textarea
          label="Summary"
          rows={20}
          maxLength={MAX_SUMMARY}
          value={draft}
          disabled={isPending}
          error={error?.fields.summary_text}
          onChange={(event) => setDraft(event.target.value)}
        />
      ) : (
        text && (
          <div
            className={`rounded-lg border-l-4 bg-slate-50 px-4 py-3 break-words whitespace-pre-wrap ${
              status === 'APPROVED' ? 'border-teal-600' : 'border-slate-300'
            }`}
          >
            {text}
          </div>
        )
      )}

      {summary.observations.length > 0 && (
        <div>
          <h4 className="font-medium text-slate-900">Documentation observations</h4>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
            {summary.observations.map((observation) => (
              <li key={observation}>{observation}</li>
            ))}
          </ul>
        </div>
      )}

      {error && <ErrorMessage error={error} />}
      {isDraft && (
        <div className="flex flex-wrap gap-3">
          {isEditing ? (
            <>
              <Button
                disabled={!isDirty || !draft.trim()}
                isLoading={isPending}
                onClick={() => change(() => updateSummary(id, draft), 'Draft saved.')}
              >
                Save draft
              </Button>
              <Button
                variant="secondary"
                disabled={isPending}
                onClick={() => setDraft(null)}
              >
                {isDirty ? 'Discard changes' : 'Stop editing'}
              </Button>
            </>
          ) : (
            <>
              {!summary.review_blocked && (
                <>
                  <Button
                    isLoading={isPending}
                    onClick={() =>
                      change(() => reviewSummary(id, 'approve'), 'Summary approved.')
                    }
                  >
                    Approve
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={isPending}
                    onClick={() => setDraft(text)}
                  >
                    Edit
                  </Button>
                </>
              )}
              <Button
                variant="secondary"
                disabled={isPending}
                onClick={() =>
                  change(() => reviewSummary(id, 'reject'), 'Summary rejected.')
                }
              >
                Reject
              </Button>
            </>
          )}
        </div>
      )}
    </article>
  )
}
