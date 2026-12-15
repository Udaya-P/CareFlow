import { useState } from 'react'
import { useParams } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import DescriptionList from '../../components/common/DescriptionList'
import EmptyState from '../../components/common/EmptyState'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/toast'
import DocumentationPanel from '../../features/documentation/DocumentationPanel'
import PrescriptionEditor from '../../features/records/PrescriptionEditor'
import RecordDetails from '../../features/records/RecordDetails'
import RecordForm from '../../features/records/RecordForm'
import { useApi } from '../../hooks/useApi'
import { VISIT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { useMutation } from '../../hooks/useMutation'
import { useUnsavedChanges } from '../../hooks/useUnsavedChanges'
import { fetchAppointment } from '../../services/appointmentService'
import { fetchQueueEntry, runQueueAction } from '../../services/queueService'
import { fetchRecords } from '../../services/recordService'
import { formatDateTime, formatTime } from '../../utils/dates'

async function loadVisit(entryId: string, signal: AbortSignal) {
  const entry = await fetchQueueEntry(entryId, signal)
  const [appointment, records] = await Promise.all([
    fetchAppointment(entry.appointment_id, signal),
    fetchRecords({ appointment: entry.appointment_id }, signal),
  ])
  return { entry, appointment, record: records.results.at(0) }
}

export default function ConsultationPage() {
  const { id = '' } = useParams()
  const visit = useApi(`visit:${id}`, (signal) => loadVisit(id, signal))
  const [isRecordDirty, setIsRecordDirty] = useState(false)
  const [isPrescriptionDirty, setIsPrescriptionDirty] = useState(false)
  const [isSummaryDirty, setIsSummaryDirty] = useState(false)
  const [isCompleting, setIsCompleting] = useState(false)
  const { run, isPending } = useMutation()
  const showToast = useToast()
  const hasUnsavedChanges = isRecordDirty || isPrescriptionDirty
  // Loading could replace what the doctor is typing, so wait until it is saved.
  useLiveReload(visit.reload, VISIT_EVENTS, { isPaused: hasUnsavedChanges || isPending })
  const blocker = useUnsavedChanges(hasUnsavedChanges || isSummaryDirty)

  const changeStatus = async (action: 'start-consultation' | 'complete-consultation') => {
    const result = await run(() => runQueueAction(id, action))
    if (!result) return
    setIsCompleting(false)
    if (!result.ok) showToast(result.error.message, 'error')
    else if (action === 'complete-consultation') showToast('Consultation completed.')
    await visit.reload()
  }

  return (
    <>
      <PageHeader
        title="Consultation"
        actions={
          <LinkButton to="/doctor/queue" variant="secondary">
            Back to queue
          </LinkButton>
        }
      />
      <AsyncContent {...visit} onRetry={visit.reload}>
        {({ entry, appointment, record }) => (
          <div className="space-y-6">
            <Card title={entry.patient?.name} action={<StatusBadge status={entry.status} />}>
              <DescriptionList
                items={[
                  ['Token', entry.token_number],
                  ['Appointment', formatDateTime(appointment.start_time)],
                  ['Reason for visit', appointment.reason_for_visit || 'Not given'],
                  [
                    'Consultation started',
                    entry.consultation_started_at && formatTime(entry.consultation_started_at),
                  ],
                ]}
              />
              {entry.status === 'CALLED' && (
                <Button
                  className="mt-6"
                  isLoading={isPending}
                  onClick={() => changeStatus('start-consultation')}
                >
                  Start consultation
                </Button>
              )}
            </Card>
            {(entry.status === 'WAITING' || entry.status === 'SKIPPED') && (
              <EmptyState title="Call this patient first">
                You can start the consultation from here once the patient is called.
              </EmptyState>
            )}
            {entry.status === 'IN_CONSULTATION' && (
              <>
                <RecordForm
                  // A saved record gets a new key, so the form starts from it.
                  key={record?.updated_at ?? 'new'}
                  appointment={appointment}
                  record={record}
                  onDirtyChange={setIsRecordDirty}
                  onSaved={visit.reload}
                />
                <PrescriptionEditor
                  record={record}
                  onDirtyChange={setIsPrescriptionDirty}
                  onSaved={visit.reload}
                />
                <div className="flex flex-wrap items-center justify-end gap-4">
                  <p className="text-slate-600">
                    {hasUnsavedChanges
                      ? 'Save or discard your changes before completing.'
                      : !record && 'Save a medical record before completing.'}
                  </p>
                  <Button
                    disabled={!record || hasUnsavedChanges}
                    onClick={() => setIsCompleting(true)}
                  >
                    Complete consultation
                  </Button>
                </div>
              </>
            )}
            {entry.status === 'COMPLETED' && record && <RecordDetails record={record} />}
            {record && (
              <DocumentationPanel
                // Its state survives completing the consultation.
                key={record.id}
                recordId={record.id}
                recordVersion={visit.data}
                isRecordDirty={hasUnsavedChanges}
                onDirtyChange={setIsSummaryDirty}
              />
            )}
            {isCompleting && (
              <ConfirmDialog
                title="Complete this consultation?"
                confirmLabel="Complete consultation"
                isPending={isPending}
                onConfirm={() => changeStatus('complete-consultation')}
                onClose={() => setIsCompleting(false)}
              >
                <p>
                  {entry.patient?.name} will be able to see the record and prescriptions, but
                  not your clinical notes. Nothing can be changed afterwards.
                </p>
                <p className="text-slate-600">Prescriptions: {record?.prescriptions.length}</p>
              </ConfirmDialog>
            )}
          </div>
        )}
      </AsyncContent>
      {blocker.state === 'blocked' && (
        <ConfirmDialog
          title="Leave without saving?"
          confirmLabel="Discard changes"
          cancelLabel="Keep editing"
          isDanger
          onConfirm={() => blocker.proceed()}
          onClose={() => blocker.reset()}
        >
          <p>Your unsaved changes to this consultation will be lost.</p>
        </ConfirmDialog>
      )}
    </>
  )
}
