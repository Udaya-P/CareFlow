import { useApi } from '../../hooks/useApi'
import { QUEUE_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { fetchQueue } from '../../services/queueService'

/** The patient's own queue entries for today. Stays up to date without a reload. */
export function useTodaysTokens() {
  const tokens = useApi('my-queue', async (signal) => (await fetchQueue({}, signal)).results)
  // A skipped patient can rejoin, so only a completed visit is final here.
  const isActive = tokens.data?.some(({ status }) => status !== 'COMPLETED') ?? false
  useLiveReload(tokens.reload, QUEUE_EVENTS, { canPoll: isActive })
  return tokens
}
