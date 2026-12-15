import { Check, LoaderCircle } from 'lucide-react'

// The steps in apps/ai_assistant/agent.py. Each is saved when it happens.
const labels: Record<string, string> = {
  RETRIEVED: 'Read the record',
  INSPECTED: 'Checked which fields are documented',
  GENERATING: 'Writing the draft',
  CORRECTING: 'Found problems in the draft',
  VALIDATED: 'Draft passed the automatic checks',
}

/** Shows only what the server has reported, so there is no percentage. */
export default function GenerationProgress({ steps }: { steps: string[] }) {
  const lastIndex = steps.length - 1
  return (
    <div role="status" className="rounded-lg border border-sky-200 bg-sky-50 p-4">
      <p className="font-medium text-sky-950">
        {steps.length === 0 ? 'Waiting for the documentation agent' : 'The agent is working'}
      </p>
      <ul className="mt-2 space-y-1.5 text-slate-700">
        {steps.map((step, index) => {
          const isCurrent = index === lastIndex && step === 'GENERATING'
          const Icon = isCurrent ? LoaderCircle : Check
          return (
            <li key={index} className="flex items-center gap-2">
              <Icon
                aria-hidden
                className={`size-4 shrink-0 text-teal-700 ${isCurrent ? 'animate-spin' : ''}`}
              />
              {labels[step] ?? step}
            </li>
          )
        })}
      </ul>
      <p className="mt-3 text-sm text-slate-600">
        This can take a few minutes. You can leave this page and come back.
      </p>
    </div>
  )
}
