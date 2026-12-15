import { useEffect, useState, type SubmitEvent } from 'react'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import ErrorMessage from '../../components/common/ErrorMessage'
import Input from '../../components/forms/Input'
import Textarea from '../../components/forms/Textarea'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { createRecord, updateRecord } from '../../services/recordService'
import type { Appointment, MedicalRecord } from '../../types/api'
import { addDays, dateOf } from '../../utils/dates'

const MAX_TEXT = 5000

interface Props {
  appointment: Appointment
  record?: MedicalRecord
  onDirtyChange: (isDirty: boolean) => void
  onSaved: () => Promise<void>
}

export default function RecordForm({ appointment, record, onDirtyChange, onSaved }: Props) {
  const [saved] = useState(() => ({
    symptoms: record?.symptoms ?? '',
    clinical_notes: record?.clinical_notes ?? '',
    diagnosis: record?.diagnosis ?? '',
    treatment_plan: record?.treatment_plan ?? '',
    follow_up_date: record?.follow_up_date ?? '',
  }))
  const [values, setValues] = useState(saved)
  const [isReloading, setIsReloading] = useState(false)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()
  const isDirty = JSON.stringify(values) !== JSON.stringify(saved)

  useEffect(() => {
    onDirtyChange(isDirty)
    return () => onDirtyChange(false)
  }, [isDirty, onDirtyChange])

  const submit = async (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const input = { ...values, follow_up_date: values.follow_up_date || null }
    const result = await run(() =>
      record ? updateRecord(record.id, input) : createRecord(appointment.id, input),
    )
    if (!result?.ok) return
    showToast('Medical record saved.')
    setIsReloading(true)
    await onSaved()
    setIsReloading(false)
  }

  const field = (name: keyof typeof values) => ({
    value: values[name],
    error: error?.fields[name],
    onChange: (event: { target: { value: string } }) =>
      setValues((current) => ({ ...current, [name]: event.target.value })),
  })

  return (
    <Card title="Medical record">
      <form onSubmit={submit}>
        <fieldset disabled={isPending || isReloading} className="space-y-5">
          {error && <ErrorMessage error={error} />}
          <Textarea label="Symptoms" isOptional maxLength={MAX_TEXT} {...field('symptoms')} />
          <Textarea
            label="Clinical notes"
            hint="Only you can see these."
            maxLength={MAX_TEXT}
            required
            {...field('clinical_notes')}
          />
          <Textarea label="Diagnosis" isOptional maxLength={MAX_TEXT} {...field('diagnosis')} />
          <Textarea
            label="Treatment plan"
            isOptional
            maxLength={MAX_TEXT}
            {...field('treatment_plan')}
          />
          <div className="max-w-xs">
            <Input
              label="Follow-up date"
              type="date"
              isOptional
              min={addDays(dateOf(appointment.start_time), 1)}
              {...field('follow_up_date')}
            />
          </div>
          <div className="flex flex-wrap justify-end gap-3">
            {isDirty && (
              <Button variant="secondary" onClick={() => setValues(saved)}>
                Discard changes
              </Button>
            )}
            <Button type="submit" disabled={!isDirty} isLoading={isPending}>
              Save record
            </Button>
          </div>
        </fieldset>
      </form>
    </Card>
  )
}
