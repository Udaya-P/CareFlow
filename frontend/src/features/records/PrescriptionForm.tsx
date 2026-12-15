import { useEffect, useState, type SubmitEvent } from 'react'
import Button from '../../components/common/Button'
import ErrorMessage from '../../components/common/ErrorMessage'
import Input from '../../components/forms/Input'
import Textarea from '../../components/forms/Textarea'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { addPrescription, updatePrescription } from '../../services/recordService'
import type { Prescription, PrescriptionInput } from '../../types/api'

interface Props {
  recordId: string
  /** Leave out to add a new prescription. */
  prescription?: Prescription
  onDirtyChange: (isDirty: boolean) => void
  onClose: () => void
  onSaved: () => Promise<void>
}

export default function PrescriptionForm({
  recordId,
  prescription,
  onDirtyChange,
  onClose,
  onSaved,
}: Props) {
  const [saved] = useState<PrescriptionInput>(() => ({
    medication_name: prescription?.medication_name ?? '',
    dosage: prescription?.dosage ?? '',
    frequency: prescription?.frequency ?? '',
    duration: prescription?.duration ?? '',
    instructions: prescription?.instructions ?? '',
  }))
  const [values, setValues] = useState(saved)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()
  const isDirty = JSON.stringify(values) !== JSON.stringify(saved)

  useEffect(() => {
    onDirtyChange(isDirty)
    return () => onDirtyChange(false)
  }, [isDirty, onDirtyChange])

  const submit = async (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const result = await run(() =>
      prescription
        ? updatePrescription(prescription.id, values)
        : addPrescription(recordId, values),
    )
    if (!result?.ok) return
    showToast('Prescription saved.')
    onClose()
    await onSaved()
  }

  const field = (name: keyof PrescriptionInput) => ({
    value: values[name],
    error: error?.fields[name],
    onChange: (event: { target: { value: string } }) =>
      setValues((current) => ({ ...current, [name]: event.target.value })),
  })

  return (
    <form onSubmit={submit} className="space-y-4 rounded-lg bg-slate-50 p-4">
      {error && <ErrorMessage error={error} />}
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Medication name"
          maxLength={200}
          required
          {...field('medication_name')}
        />
        <Input label="Dosage" maxLength={100} required {...field('dosage')} />
        <Input label="Frequency" maxLength={100} required {...field('frequency')} />
        <Input label="Duration" maxLength={100} required {...field('duration')} />
      </div>
      <Textarea
        label="Instructions"
        isOptional
        rows={2}
        maxLength={5000}
        {...field('instructions')}
      />
      <div className="flex justify-end gap-3">
        <Button variant="secondary" onClick={onClose} disabled={isPending}>
          Discard
        </Button>
        <Button type="submit" isLoading={isPending}>
          Save prescription
        </Button>
      </div>
    </form>
  )
}
