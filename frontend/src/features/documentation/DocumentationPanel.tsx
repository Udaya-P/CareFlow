import { useEffect, useRef, useState } from 'react'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import ErrorMessage from '../../components/common/ErrorMessage'
import { useToast } from '../../context/toast'
import { useApi } from '../../hooks/useApi'
import { DOCUMENTATION_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { useMutation } from '../../hooks/useMutation'
import { fetchSummaries, generateSummary } from '../../services/documentationService'
import type { AISummary } from '../../types/api'
import { formatDateTime } from '../../utils/dates'
import GenerationProgress from './GenerationProgress'
import SummaryVersion from './SummaryVersion'

interface Props {
  recordId: string
  /** Changes when the record is saved, so outdated drafts are marked. */
  recordVersion?: unknown
  /** The doctor has changes that the agent would not see yet. */
  isRecordDirty?: boolean
  onDirtyChange?: (isDirty: boolean) => void
}

/** Demo summaries that wait for a model were never sent to one. */
const isRunning = (summary: AISummary) =>
  summary.status === 'PENDING' && summary.is_agent_output

export default function DocumentationPanel({
  recordId,
  recordVersion,
  isRecordDirty = false,
  onDirtyChange,
}: Props) {
  const summaries = useApi(`summaries:${recordId}`, (signal) =>
    fetchSummaries(recordId, signal),
  )
  const { reload } = summaries
  const { run, isPending, error } = useMutation()
  const [isEditing, setIsEditing] = useState(false)
  const showToast = useToast()
  useLiveReload(reload, DOCUMENTATION_EVENTS, { isPaused: isEditing || isPending })

  const loadedVersion = useRef(recordVersion)
  useEffect(() => {
    if (isEditing || loadedVersion.current === recordVersion) return
    loadedVersion.current = recordVersion
    void reload()
  }, [recordVersion, isEditing, reload])

  const generate = async () => {
    const result = await run(() => generateSummary(recordId))
    if (result?.ok) showToast('The documentation agent has started.')
    await reload()
  }

  return (
    <Card title="Documentation agent">
      <p className="mb-5 max-w-prose text-slate-600">
        Organizes this record into a draft summary with an AI model on the clinic's own
        computer. It is optional, only you can see it, and it never changes the record.
      </p>
      <AsyncContent {...summaries} onRetry={reload} skeletonRows={2}>
        {({ results, count }) => {
          const running = results.find(isRunning)
          const versions = results.filter((summary) => summary !== running)
          const [latest, ...earlier] = versions
          const numberOf = (summary: AISummary) => count - results.indexOf(summary)
          return (
            <div className="space-y-6">
              {running && <GenerationProgress steps={running.steps} />}
              {latest && (
                <SummaryVersion
                  key={latest.id}
                  summary={latest}
                  number={numberOf(latest)}
                  onEditingChange={setIsEditing}
                  onDirtyChange={onDirtyChange}
                  onChanged={reload}
                />
              )}
              {error && <ErrorMessage error={error} />}
              {!running && (
                <div className="flex flex-wrap items-center gap-4">
                  <Button
                    variant={latest ? 'secondary' : 'primary'}
                    disabled={isRecordDirty || isEditing}
                    isLoading={isPending}
                    onClick={generate}
                  >
                    {latest ? 'Generate a new version' : 'Generate documentation'}
                  </Button>
                  {isRecordDirty && (
                    <p className="text-slate-600">Save your changes to the record first.</p>
                  )}
                </div>
              )}
              {earlier.length > 0 && (
                <details>
                  <summary className="font-medium text-teal-800">
                    Earlier versions ({earlier.length})
                  </summary>
                  <ul className="mt-3 divide-y divide-slate-200">
                    {earlier.map((summary) => (
                      <li key={summary.id} className="py-5">
                        <SummaryVersion
                          summary={summary}
                          number={numberOf(summary)}
                          onChanged={reload}
                        />
                      </li>
                    ))}
                  </ul>
                </details>
              )}
              {latest && (
                <p className="text-sm text-slate-500">
                  Latest request: {formatDateTime((running ?? latest).created_at)}
                </p>
              )}
            </div>
          )
        }}
      </AsyncContent>
    </Card>
  )
}
