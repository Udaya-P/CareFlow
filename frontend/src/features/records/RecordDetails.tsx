import Card from '../../components/common/Card'
import DescriptionList from '../../components/common/DescriptionList'
import type { MedicalRecord } from '../../types/api'
import { formatDate, formatDateTime } from '../../utils/dates'
import { doctorName } from '../../utils/format'
import PrescriptionDetails from './PrescriptionDetails'

/** A read-only record. Clinical notes are present only when the API sends them. */
export default function RecordDetails({ record }: { record: MedicalRecord }) {
  return (
    <div className="space-y-6">
      <Card title="Visit">
        <DescriptionList
          items={[
            ['Patient', record.patient?.name],
            ['Date', formatDateTime(record.visit_time)],
            ['Doctor', doctorName(record.doctor)],
            ['Clinic', record.clinic.name],
          ]}
        />
      </Card>
      <Card title="Medical record">
        <DescriptionList
          items={[
            ['Symptoms', record.symptoms || 'Not recorded'],
            ['Diagnosis', record.diagnosis || 'Not recorded'],
            ['Treatment plan', record.treatment_plan || 'Not recorded'],
            [
              'Follow-up date',
              record.follow_up_date ? formatDate(record.follow_up_date) : 'None set',
            ],
            ['Clinical notes (not shown to the patient)', record.clinical_notes],
          ]}
        />
      </Card>
      <Card title="Prescriptions">
        {record.prescriptions.length === 0 ? (
          <p className="text-slate-600">Nothing was prescribed at this visit.</p>
        ) : (
          <ul className="divide-y divide-slate-200">
            {record.prescriptions.map((prescription) => (
              <li key={prescription.id} className="py-3 first:pt-0 last:pb-0">
                <PrescriptionDetails prescription={prescription} />
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
