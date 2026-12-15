import { useApi } from '../../hooks/useApi'
import { APPOINTMENT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { fetchAppointments } from '../../services/appointmentService'
import { today } from '../../utils/dates'

const LIMIT = 100

/**
 * The user's appointments from today on, soonest first. The API sorts latest
 * first and returns at most 100, so beyond that the soonest would be missing.
 */
export function useUpcoming() {
  const upcoming = useApi(`upcoming:${today()}`, async (signal) => {
    const { results, count } = await fetchAppointments(
      { date_from: today(), page_size: LIMIT },
      signal,
    )
    return { appointments: results.reverse(), isIncomplete: count > LIMIT }
  })
  useLiveReload(upcoming.reload, APPOINTMENT_EVENTS)
  return upcoming
}
