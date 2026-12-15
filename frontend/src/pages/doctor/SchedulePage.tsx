import { useState } from 'react'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import PageHeader from '../../components/common/PageHeader'
import StatusBadge from '../../components/common/StatusBadge'
import Input from '../../components/forms/Input'
import Select from '../../components/forms/Select'
import BulkSlotDialog from '../../features/schedule/BulkSlotDialog'
import SlotDialog from '../../features/schedule/SlotDialog'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { fetchSlots } from '../../services/slotService'
import type { ManagedSlot } from '../../types/api'
import { addDays, formatDate, formatTimeRange, groupByDate, today } from '../../utils/dates'
import { hasStarted } from '../../utils/eligibility'

const DAYS_SHOWN = 7
// The API's largest page. Seven normal days have 84 slots.
const LIMIT = 100

export default function SchedulePage() {
  const [filters, setFilters] = useFilters({ date_from: today(), is_active: '', is_booked: '' })
  const [openDialog, setOpenDialog] = useState<'new' | 'bulk' | ManagedSlot | null>(null)
  const from = filters.date_from || today()
  const request = {
    ...filters,
    date_from: from,
    date_to: addDays(from, DAYS_SHOWN - 1),
    page_size: LIMIT,
  }
  const slots = useApi(`slots:${JSON.stringify(request)}`, (signal) =>
    fetchSlots(request, signal),
  )
  const dialogProps = {
    onClose: () => setOpenDialog(null),
    onChanged: () => void slots.reload(),
  }

  return (
    <>
      <PageHeader
        title="My schedule"
        description={`${formatDate(from)} to ${formatDate(request.date_to)}`}
        actions={
          <>
            <Button variant="secondary" onClick={() => setOpenDialog('new')}>
              Add one slot
            </Button>
            <Button onClick={() => setOpenDialog('bulk')}>Add several days</Button>
          </>
        }
      />
      <FilterBar>
        <Input
          label="Week starting"
          type="date"
          value={filters.date_from}
          onChange={(event) => setFilters({ date_from: event.target.value })}
        />
        <Select
          label="Slots"
          value={filters.is_active}
          onChange={(event) => setFilters({ is_active: event.target.value })}
        >
          <option value="">Active and inactive</option>
          <option value="true">Active only</option>
          <option value="false">Inactive only</option>
        </Select>
        <Select
          label="Bookings"
          value={filters.is_booked}
          onChange={(event) => setFilters({ is_booked: event.target.value })}
        >
          <option value="">Booked and not booked</option>
          <option value="true">Booked only</option>
          <option value="false">Not booked</option>
        </Select>
        <div className="flex gap-2 self-end">
          <Button
            variant="secondary"
            onClick={() => setFilters({ date_from: addDays(from, -DAYS_SHOWN) })}
          >
            Earlier
          </Button>
          <Button
            variant="secondary"
            onClick={() => setFilters({ date_from: addDays(from, DAYS_SHOWN) })}
          >
            Later
          </Button>
        </div>
      </FilterBar>
      <AsyncContent {...slots} onRetry={slots.reload}>
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="No slots in this week">
              Add slots so that patients can book you.
            </EmptyState>
          ) : (
            <div className="space-y-6">
              {count > LIMIT && (
                <p className="rounded-lg bg-amber-50 px-4 py-3 text-amber-950">
                  Showing the first {LIMIT} of {count} slots. Choose a later start date to see
                  the rest.
                </p>
              )}
              {groupByDate(results).map(([date, daySlots]) => (
                <Card key={date} title={formatDate(date)}>
                  <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                    {daySlots.map((slot) => (
                      <li key={slot.id}>
                        <SlotTile slot={slot} onOpen={() => setOpenDialog(slot)} />
                      </li>
                    ))}
                  </ul>
                </Card>
              ))}
            </div>
          )
        }
      </AsyncContent>
      {openDialog === 'bulk' && <BulkSlotDialog {...dialogProps} />}
      {openDialog === 'new' && <SlotDialog defaultDate={from} {...dialogProps} />}
      {openDialog !== null && typeof openDialog === 'object' && (
        <SlotDialog slot={openDialog} defaultDate={from} {...dialogProps} />
      )}
    </>
  )
}

function SlotTile({ slot, onOpen }: { slot: ManagedSlot; onOpen: () => void }) {
  const isPast = hasStarted(slot.start_time)
  const content = (
    <>
      <span className="font-medium tabular-nums">
        {formatTimeRange(slot.start_time, slot.end_time)}
      </span>
      <StatusBadge status={slot.is_booked ? 'BOOKED' : slot.is_active ? 'FREE' : 'INACTIVE'} />
    </>
  )
  const layout =
    'flex min-h-12 w-full items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-left'
  // Booked and past slots cannot be changed, so they are not buttons.
  return slot.is_booked || isPast ? (
    <div className={`${layout} bg-slate-50 text-slate-600`}>{content}</div>
  ) : (
    <button type="button" onClick={onOpen} className={`${layout} hover:border-teal-700`}>
      {content}
    </button>
  )
}
