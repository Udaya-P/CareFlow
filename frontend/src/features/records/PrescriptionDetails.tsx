import type { Prescription } from '../../types/api'

export default function PrescriptionDetails({ prescription }: { prescription: Prescription }) {
  const { medication_name, dosage, frequency, duration, instructions } = prescription
  return (
    <div className="min-w-0">
      <p className="font-medium break-words text-slate-900">{medication_name}</p>
      <p className="break-words text-slate-700">
        {[dosage, frequency, duration].join(' · ')}
      </p>
      {instructions && (
        <p className="mt-1 break-words whitespace-pre-line text-slate-600">{instructions}</p>
      )}
    </div>
  )
}
