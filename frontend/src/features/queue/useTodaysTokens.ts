import { useApi } from '../../hooks/useApi'
import { usePolling } from '../../hooks/usePolling'
import { fetchQueue } from '../../services/queueService'

/** The patient's own queue entries for today. Polls until every visit has ended. */
export function useTodaysTokens() {
  const tokens = useApi('my-queue', async (signal) => (await fetchQueue({}, signal)).results)
  // A skipped patient can rejoin, so only a completed visit is final here.
  const isActive = tokens.data?.some(({ status }) => status !== 'COMPLETED') ?? false
  usePolling(tokens.reload, isActive)
  return tokens
}
