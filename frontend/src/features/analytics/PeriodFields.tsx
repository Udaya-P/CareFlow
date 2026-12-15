import Input from '../../components/forms/Input'
import type { PeriodFilters } from '../../services/analyticsService'

interface Props {
  filters: PeriodFilters
  errors?: Record<string, string>
  onChange: (changes: Partial<PeriodFilters>) => void
}

export default function PeriodFields({ filters, errors, onChange }: Props) {
  return (
    <>
      <Input
        label="Visits from"
        type="date"
        value={filters.date_from}
        max={filters.date_to}
        error={errors?.date_from}
        onChange={(event) => onChange({ date_from: event.target.value })}
      />
      <Input
        label="Visits to"
        type="date"
        value={filters.date_to}
        min={filters.date_from}
        error={errors?.date_to}
        onChange={(event) => onChange({ date_to: event.target.value })}
      />
    </>
  )
}
