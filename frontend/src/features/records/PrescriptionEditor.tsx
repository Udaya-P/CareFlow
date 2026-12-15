import { useState } from 'react'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { deletePrescription } from '../../services/recordService'
import type { MedicalRecord, Prescription } from '../../types/api'
import PrescriptionDetails from './PrescriptionDetails'
import PrescriptionForm from './PrescriptionForm'

interface Props {
  record?: MedicalRecord
  onDirtyChange: (isDirty: boolean) => void
  onSaved: () => Promise<void>
}

export default function PrescriptionEditor({ record, onDirtyChange, onSaved }: Props) {
  // One form at a time, so there is never more than one unsaved prescription.
  const [editing, setEditing] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<Prescription | null>(null)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()

  const remove = async (prescription: Prescription) => {
    const result = await run(() => deletePrescription(prescription.id))
    if (!result?.ok) return
    showToast('Prescription deleted.')
    setDeleting(null)
    await onSaved()
  }

  const form = (prescription?: Prescription) =>
    record && (
      <PrescriptionForm
        recordId={record.id}
        prescription={prescription}
        onDirtyChange={onDirtyChange}
        onClose={() => setEditing(null)}
        onSaved={onSaved}
      />
    )

  return (
    <Card
      title="Prescriptions"
      action={
        record &&
        editing === null && (
          <Button variant="secondary" size="small" onClick={() => setEditing('new')}>
            Add prescription
          </Button>
        )
      }
    >
      {!record && (
        <p className="text-slate-600">Save the medical record first, then add prescriptions.</p>
      )}
      {record?.prescriptions.length === 0 && editing === null && (
        <p className="text-slate-600">None added. Prescriptions are optional.</p>
      )}
      <ul className="divide-y divide-slate-200">
        {record?.prescriptions.map((prescription) => (
          <li key={prescription.id} className="py-4 first:pt-0 last:pb-0">
            {editing === prescription.id ? (
              form(prescription)
            ) : (
              <div className="flex flex-wrap items-start justify-between gap-3">
                <PrescriptionDetails prescription={prescription} />
                {editing === null && (
                  <div className="flex gap-2">
                    <Button
                      variant="secondary"
                      size="small"
                      aria-label={`Edit ${prescription.medication_name}`}
                      onClick={() => setEditing(prescription.id)}
                    >
                      Edit
                    </Button>
                    <Button
                      variant="secondary"
                      size="small"
                      aria-label={`Delete ${prescription.medication_name}`}
                      onClick={() => setDeleting(prescription)}
                    >
                      Delete
                    </Button>
                  </div>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      {editing === 'new' && <div className="mt-4 first:mt-0">{form()}</div>}
      {deleting && (
        <ConfirmDialog
          title="Delete this prescription?"
          confirmLabel="Delete prescription"
          isDanger
          isPending={isPending}
          error={error}
          onConfirm={() => remove(deleting)}
          onClose={() => setDeleting(null)}
        >
          <PrescriptionDetails prescription={deleting} />
        </ConfirmDialog>
      )}
    </Card>
  )
}
