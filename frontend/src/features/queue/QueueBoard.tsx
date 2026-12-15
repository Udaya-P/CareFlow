import { RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import DataTable, { type Column } from '../../components/common/DataTable'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import Pagination from '../../components/common/Pagination'
import StatusBadge from '../../components/common/StatusBadge'
import Input from '../../components/forms/Input'
import Select from '../../components/forms/Select'
import { useCurrentUser } from '../../context/auth'
import { useToast } from '../../context/toast'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { QUEUE_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { useLiveStatus } from '../../hooks/useLiveStatus'
import { useMutation } from '../../hooks/useMutation'
import {
  callNext,
  fetchQueue,
  runQueueAction,
  type QueueAction,
} from '../../services/queueService'
import type { QueueEntry } from '../../types/api'
import { formatTime, today } from '../../utils/dates'
import { isPastNoShowGrace } from '../../utils/eligibility'
import { doctorName } from '../../utils/format'
import NoShowDialog from '../appointments/NoShowDialog'
import { ClinicSelect, DepartmentSelect, DoctorSelect } from '../FilterFields'

const PAGE_SIZE = 50
const isWithDoctor = ({ status }: QueueEntry) =>
  status === 'CALLED' || status === 'IN_CONSULTATION'

const doneMessages: Record<QueueAction, string> = {
  call: 'called',
  skip: 'skipped',
  rejoin: 'is back in the queue',
  'start-consultation': 'is now in consultation',
  'complete-consultation': 'is finished',
}

/** The daily queue, for doctors (their own), receptionists and admins. */
export default function QueueBoard() {
  const { role, profile } = useCurrentUser()
  const isDoctor = role === 'DOCTOR'
  const isAdmin = role === 'ADMIN'
  const navigate = useNavigate()
  const showToast = useToast()
  const { run, isPending } = useMutation()
  const [noShow, setNoShow] = useState<QueueEntry | null>(null)
  const [filters, setFilters] = useFilters({
    date: today(),
    clinic: '',
    department: '',
    doctor: '',
    status: '',
    page: '1',
  })
  const request = { ...filters, page: Number(filters.page), page_size: PAGE_SIZE }
  const queue = useApi(`queue:${JSON.stringify(request)}`, (signal) =>
    fetchQueue(request, signal),
  )
  const isToday = (filters.date || today()) === today()
  useLiveReload(queue.reload, QUEUE_EVENTS, { canPoll: isToday })
  const isLive = useLiveStatus() === 'live'

  const entries = queue.data?.results ?? []
  const busyDoctors = new Set(entries.filter(isWithDoctor).map(({ doctor }) => doctor.id))
  const clinic = isAdmin ? filters.clinic : (profile?.clinic?.id ?? '')

  const perform = async (action: QueueAction | 'call-next', entry?: QueueEntry) => {
    const result = await run(() =>
      entry && action !== 'call-next'
        ? runQueueAction(entry.id, action)
        : callNext(isDoctor ? undefined : filters.doctor),
    )
    if (!result) return
    if (!result.ok) {
      showToast(result.error.message, 'error')
    } else if (action === 'start-consultation') {
      navigate(`/doctor/consultations/${result.data.id}`)
      return
    } else {
      const { token_number, patient } = result.data
      const done = doneMessages[action === 'call-next' ? 'call' : action]
      showToast(`Token ${token_number}, ${patient?.name}, ${done}.`)
    }
    void queue.reload()
  }

  const columns: Column<QueueEntry>[] = [
    {
      header: 'Token',
      cell: ({ token_number }) => (
        <span className="text-2xl font-semibold text-teal-900 tabular-nums">{token_number}</span>
      ),
    },
    {
      header: 'Patient',
      cell: ({ patient, checked_in_at }) => (
        <>
          <p className="font-medium text-slate-900">{patient?.name}</p>
          <p className="text-sm text-slate-600">Checked in {formatTime(checked_in_at)}</p>
        </>
      ),
    },
    { header: 'Appointment', cell: ({ start_time }) => formatTime(start_time) },
    ...(isDoctor
      ? []
      : [
          {
            header: 'Doctor',
            cell: ({ doctor, department, clinic: branch }: QueueEntry) => (
              <>
                <p>{doctorName(doctor)}</p>
                <p className="text-sm text-slate-600">
                  {department.name}
                  {isAdmin && `, ${branch.name}`}
                </p>
              </>
            ),
          },
        ]),
    {
      header: 'Status',
      cell: ({ status, consultation_started_at, consultation_completed_at }) => (
        <>
          <StatusBadge status={status} />
          {consultation_started_at && (
            <p className="mt-1 text-sm text-slate-600">
              {consultation_completed_at
                ? `Finished ${formatTime(consultation_completed_at)}`
                : `Started ${formatTime(consultation_started_at)}`}
            </p>
          )}
        </>
      ),
    },
    { header: 'Actions', cell: (entry) => renderActions(entry) },
  ]

  function renderActions(entry: QueueEntry) {
    const { status } = entry
    const act = (action: QueueAction, label: string, isPrimary = false) => (
      <Button
        key={action}
        size="small"
        variant={isPrimary ? 'primary' : 'secondary'}
        disabled={isPending}
        onClick={() => perform(action, entry)}
      >
        {label}
      </Button>
    )
    const canMarkNoShow =
      !isDoctor &&
      ['WAITING', 'CALLED', 'SKIPPED'].includes(status) &&
      isPastNoShowGrace(entry.start_time)
    return (
      <div className="flex flex-wrap gap-2">
        {isToday && status === 'WAITING' && !busyDoctors.has(entry.doctor.id) && act('call', 'Call')}
        {isToday &&
          isDoctor &&
          status === 'CALLED' &&
          act('start-consultation', 'Start consultation', true)}
        {isToday && (status === 'WAITING' || status === 'CALLED') && act('skip', 'Skip')}
        {isToday && status === 'SKIPPED' && act('rejoin', 'Rejoin')}
        {isDoctor && (status === 'IN_CONSULTATION' || status === 'COMPLETED') && (
          <LinkButton
            to={`/doctor/consultations/${entry.id}`}
            size="small"
            variant={status === 'COMPLETED' ? 'secondary' : 'primary'}
          >
            {status === 'COMPLETED' ? 'View visit' : 'Open consultation'}
          </LinkButton>
        )}
        {canMarkNoShow && (
          <Button size="small" variant="secondary" onClick={() => setNoShow(entry)}>
            No-show
          </Button>
        )}
      </div>
    )
  }

  const needsDoctor = !isDoctor && !filters.doctor
  const isBusy = busyDoctors.size > 0

  return (
    <>
      <PageHeader
        title={isAdmin ? 'Queues' : 'Queue'}
        description={
          isToday
            ? isLive
              ? 'Updates automatically.'
              : 'Updates every 20 seconds.'
            : 'Only unfinished visits can be changed on past dates.'
        }
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => void queue.reload()}
              isLoading={queue.isFetching}
            >
              {!queue.isFetching && <RefreshCw aria-hidden className="size-4" />}
              Refresh
            </Button>
            {isToday && (
              <Button
                onClick={() => perform('call-next')}
                isLoading={isPending}
                disabled={needsDoctor || isBusy}
              >
                Call next patient
              </Button>
            )}
          </>
        }
      />
      {isToday && (needsDoctor || isBusy) && (
        <p className="-mt-3 mb-4 text-sm text-slate-600 sm:text-right">
          {needsDoctor
            ? 'Choose a doctor to call the next patient.'
            : 'Finish or skip the current patient before calling the next.'}
        </p>
      )}
      <FilterBar>
        <Input
          label="Date"
          type="date"
          value={filters.date}
          onChange={(event) => setFilters({ date: event.target.value })}
        />
        {isAdmin && (
          <ClinicSelect
            value={filters.clinic}
            onChange={(value) => setFilters({ clinic: value, department: '', doctor: '' })}
          />
        )}
        {!isDoctor && (
          <>
            <DepartmentSelect
              clinic={clinic}
              value={filters.department}
              onChange={(department) => setFilters({ department, doctor: '' })}
            />
            <DoctorSelect
              clinic={clinic}
              department={filters.department}
              value={filters.doctor}
              onChange={(doctor) => setFilters({ doctor })}
            />
          </>
        )}
        <Select
          label="Status"
          value={filters.status}
          onChange={(event) => setFilters({ status: event.target.value })}
        >
          <option value="">Any status</option>
          <option value="WAITING">Waiting</option>
          <option value="CALLED">Called</option>
          <option value="IN_CONSULTATION">In consultation</option>
          <option value="SKIPPED">Skipped</option>
          <option value="COMPLETED">Completed</option>
        </Select>
      </FilterBar>
      <AsyncContent data={queue.data} error={queue.error} onRetry={queue.reload}>
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="Nobody is in this queue">
              Patients appear here once reception checks them in.
            </EmptyState>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-3 sm:p-4">
              <DataTable
                caption="Queue"
                columns={columns}
                rows={results}
                rowKey={({ id }) => id}
              />
              <Pagination
                page={request.page}
                pageSize={PAGE_SIZE}
                count={count}
                onChange={(page) => setFilters({ page: String(page) })}
              />
            </div>
          )
        }
      </AsyncContent>
      {noShow && (
        <NoShowDialog
          appointmentId={noShow.appointment_id}
          patientName={noShow.patient?.name}
          onClose={() => setNoShow(null)}
          onChanged={() => void queue.reload()}
        />
      )}
    </>
  )
}
