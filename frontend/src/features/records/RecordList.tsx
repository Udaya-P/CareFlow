import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'
import type { MedicalRecord } from '../../types/api'
import { dateOf, formatDate } from '../../utils/dates'
import { doctorName } from '../../utils/format'

export default function RecordList({
  records,
  basePath,
}: {
  records: MedicalRecord[]
  basePath: string
}) {
  return (
    <ul className="divide-y divide-slate-200">
      {records.map((record) => (
        <li key={record.id}>
          <Link
            to={`${basePath}/${record.id}`}
            className="-mx-2 flex items-center gap-4 rounded-lg px-2 py-3 hover:bg-slate-50"
          >
            <span className="min-w-0 grow">
              <span className="block font-medium text-slate-900">
                {record.patient?.name ?? (record.diagnosis || 'Diagnosis not recorded')}
              </span>
              <span className="block text-slate-600">
                {[
                  formatDate(dateOf(record.visit_time)),
                  record.patient ? record.diagnosis : doctorName(record.doctor),
                ]
                  .filter(Boolean)
                  .join(', ')}
              </span>
            </span>
            <ChevronRight aria-hidden className="size-5 shrink-0 text-slate-400" />
          </Link>
        </li>
      ))}
    </ul>
  )
}
