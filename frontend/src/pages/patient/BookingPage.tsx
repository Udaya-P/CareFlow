import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import DescriptionList from '../../components/common/DescriptionList'
import EmptyState from '../../components/common/EmptyState'
import ErrorMessage from '../../components/common/ErrorMessage'
import PageHeader from '../../components/common/PageHeader'
import Textarea from '../../components/forms/Textarea'
import SlotPicker from '../../features/appointments/SlotPicker'
import { useApi } from '../../hooks/useApi'
import { useMutation } from '../../hooks/useMutation'
import { bookAppointment } from '../../services/appointmentService'
import { fetchDoctor } from '../../services/clinicService'
import type { FreeSlot } from '../../types/api'
import { dateOf, formatDate, formatTimeRange } from '../../utils/dates'
import { doctorName, formatFee } from '../../utils/format'

export default function BookingPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const doctor = useApi(`doctor:${id}`, (signal) => fetchDoctor(id, signal))
  const [slot, setSlot] = useState<FreeSlot | null>(null)
  const [slotVersion, setSlotVersion] = useState(0)
  const [reason, setReason] = useState('')
  const [isReviewing, setIsReviewing] = useState(false)
  const { run, isPending, error, clearError } = useMutation()

  const book = async () => {
    if (!slot) return
    const result = await run(() => bookAppointment(slot.id, reason))
    if (!result) return
    if (result.ok) {
      navigate(`/patient/appointments/${result.data.id}`, {
        replace: true,
        state: { justBooked: true },
      })
      return
    }
    setIsReviewing(false)
    // Someone else may have taken it, so never offer the same list again.
    setSlot(null)
    setSlotVersion((version) => version + 1)
  }

  return (
    <>
      <PageHeader title="Book an appointment" />
      <AsyncContent {...doctor} onRetry={doctor.reload}>
        {(details) => (
          <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
            <div className="min-w-0 space-y-6">
              {error && <ErrorMessage error={error} />}
              {details.is_available ? (
                <>
                  <Card title="Choose a time">
                    <SlotPicker
                      doctorId={id}
                      selected={slot}
                      version={slotVersion}
                      onSelect={(chosen) => {
                        setSlot(chosen)
                        if (chosen) clearError()
                      }}
                    />
                  </Card>
                  <Card title="Your visit">
                    <Textarea
                      label="Reason for visit"
                      isOptional
                      hint="Only you and your doctor can see this."
                      maxLength={1000}
                      value={reason}
                      onChange={(event) => setReason(event.target.value)}
                    />
                  </Card>
                  <div className="flex flex-wrap items-center justify-end gap-4">
                    {!slot && <p className="text-slate-600">Choose a time to continue.</p>}
                    <Button disabled={!slot} onClick={() => setIsReviewing(true)}>
                      Review booking
                    </Button>
                  </div>
                </>
              ) : (
                <EmptyState title="Not accepting bookings">
                  {doctorName(details)} is not taking new appointments at the moment.
                </EmptyState>
              )}
            </div>
            <Card title={doctorName(details)}>
              <dl className="space-y-3">
                {[
                  ['Specialization', details.specialization],
                  ['Qualification', details.qualification],
                  ['Experience', `${details.years_of_experience} years`],
                  ['Clinic', `${details.clinic.name}, ${details.department.name}`],
                  ['Consultation fee', formatFee(details.consultation_fee)],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-sm text-slate-500">{label}</dt>
                    <dd className="text-slate-900">{value}</dd>
                  </div>
                ))}
              </dl>
            </Card>
            {isReviewing && slot && (
              <ConfirmDialog
                title="Check your booking"
                confirmLabel="Book appointment"
                isPending={isPending}
                onConfirm={book}
                onClose={() => setIsReviewing(false)}
              >
                <DescriptionList
                  items={[
                    ['Doctor', doctorName(details)],
                    ['Clinic', details.clinic.name],
                    ['Date', formatDate(dateOf(slot.start_time))],
                    ['Time', formatTimeRange(slot.start_time, slot.end_time)],
                    ['Consultation fee', formatFee(details.consultation_fee)],
                    ['Reason', reason.trim()],
                  ]}
                />
              </ConfirmDialog>
            )}
          </div>
        )}
      </AsyncContent>
    </>
  )
}
