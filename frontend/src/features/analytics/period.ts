import { addDays, today } from '../../utils/dates'

/** Same as the API's default: 30 days, ending today. */
export const defaultPeriod = () => ({ date_from: addDays(today(), -29), date_to: today() })
