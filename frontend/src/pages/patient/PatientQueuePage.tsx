import { RefreshCw } from 'lucide-react'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import PageHeader from '../../components/common/PageHeader'
import PatientQueueTickets from '../../features/queue/PatientQueueTickets'
import { useTodaysTokens } from '../../features/queue/useTodaysTokens'

export default function PatientQueuePage() {
  const tokens = useTodaysTokens()
  return (
    <>
      <PageHeader
        title="My queue"
        description="Your place updates automatically while you wait."
        actions={
          <Button
            variant="secondary"
            onClick={() => void tokens.reload()}
            isLoading={tokens.isFetching}
          >
            {!tokens.isFetching && <RefreshCw aria-hidden className="size-4" />}
            Refresh
          </Button>
        }
      />
      <AsyncContent {...tokens} onRetry={tokens.reload} skeletonRows={2}>
        {(entries) =>
          entries.length === 0 ? (
            <EmptyState title="You are not in a queue today">
              Check in at reception on the day of your appointment to get a token.
            </EmptyState>
          ) : (
            <PatientQueueTickets entries={entries} />
          )
        }
      </AsyncContent>
    </>
  )
}
