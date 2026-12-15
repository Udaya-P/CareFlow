import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import PageHeader from '../../components/common/PageHeader'
import StatusBadge from '../../components/common/StatusBadge'
import { useApi } from '../../hooks/useApi'
import { useClinics } from '../../hooks/useDirectory'
import { useFilters } from '../../hooks/useFilters'
import { fetchDepartments, fetchDoctors } from '../../services/clinicService'
import type { Clinic } from '../../types/api'
import { doctorName, formatFee } from '../../utils/format'

export default function ClinicDirectoryPage() {
  const clinics = useClinics()
  const [filters, setFilters] = useFilters({ clinic: '' })

  return (
    <>
      <PageHeader title="Clinics" description="Departments and doctors. This page is read-only." />
      <AsyncContent {...clinics} onRetry={clinics.reload}>
        {(list) => {
          const selected = list.find(({ id }) => id === filters.clinic) ?? list.at(0)
          if (!selected) return <EmptyState title="There are no active clinics" />
          return (
            <div className="space-y-6">
              <div className="flex flex-wrap gap-2">
                {list.map(({ id, name }) => (
                  <button
                    key={id}
                    type="button"
                    aria-pressed={id === selected.id}
                    onClick={() => setFilters({ clinic: id })}
                    className="min-h-11 rounded-lg border border-slate-300 bg-white px-4 font-medium hover:border-teal-700 aria-pressed:border-teal-700 aria-pressed:bg-teal-700 aria-pressed:text-white"
                  >
                    {name}
                  </button>
                ))}
              </div>
              <ClinicDetails key={selected.id} clinic={selected} />
            </div>
          )
        }}
      </AsyncContent>
    </>
  )
}

function ClinicDetails({ clinic }: { clinic: Clinic }) {
  const staff = useApi(`clinic-staff:${clinic.id}`, async (signal) => {
    const [departments, doctors] = await Promise.all([
      fetchDepartments(clinic.id, signal),
      fetchDoctors({ clinic: clinic.id, page_size: 100 }, signal),
    ])
    return departments.map((department) => ({
      ...department,
      doctors: doctors.results.filter((doctor) => doctor.department.id === department.id),
    }))
  })

  return (
    <>
      <address className="text-slate-700 not-italic">
        {clinic.address}, {clinic.city}
        <br />
        {clinic.phone_number}, {clinic.email}
      </address>
      <AsyncContent {...staff} onRetry={staff.reload}>
        {(departments) => (
          <div className="space-y-6">
            {departments.map((department) => (
              <Card key={department.id} title={department.name}>
                {department.description && (
                  <p className="-mt-2 mb-4 text-slate-600">{department.description}</p>
                )}
                {department.doctors.length === 0 ? (
                  <p className="text-slate-600">No active doctors.</p>
                ) : (
                  <ul className="divide-y divide-slate-200">
                    {department.doctors.map((doctor) => (
                      <li
                        key={doctor.id}
                        className="flex flex-wrap items-center justify-between gap-3 py-3"
                      >
                        <div>
                          <p className="font-medium text-slate-900">{doctorName(doctor)}</p>
                          <p className="text-sm text-slate-600">
                            {doctor.specialization}, {doctor.years_of_experience} years,{' '}
                            {formatFee(doctor.consultation_fee)}
                          </p>
                        </div>
                        <StatusBadge
                          status={doctor.is_available ? 'AVAILABLE' : 'UNAVAILABLE'}
                        />
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            ))}
          </div>
        )}
      </AsyncContent>
    </>
  )
}
