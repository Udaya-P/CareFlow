import { useState } from 'react'
import AsyncContent from '../../components/common/AsyncContent'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import Pagination from '../../components/common/Pagination'
import StatusBadge from '../../components/common/StatusBadge'
import Input from '../../components/forms/Input'
import Select from '../../components/forms/Select'
import { ClinicSelect, DepartmentSelect } from '../../features/FilterFields'
import { useApi } from '../../hooks/useApi'
import { useDebounced } from '../../hooks/useDebounced'
import { useDoctorOptions } from '../../hooks/useDirectory'
import { useFilters } from '../../hooks/useFilters'
import { fetchDoctors } from '../../services/clinicService'
import type { Doctor } from '../../types/api'
import { doctorName, formatFee } from '../../utils/format'

const PAGE_SIZE = 12

export default function FindDoctorPage() {
  const [filters, setFilters] = useFilters({
    clinic: '',
    department: '',
    specialization: '',
    is_available: '',
    page: '1',
  })
  const [search, setSearch] = useState('')
  const settledSearch = useDebounced(search.trim())
  // The API has no list of specializations, so collect them from the doctors.
  const allDoctors = useDoctorOptions('')
  const specializations = [
    ...new Set(allDoctors.data?.map(({ specialization }) => specialization)),
  ].sort()

  const request = {
    ...filters,
    search: settledSearch,
    page: Number(filters.page),
    page_size: PAGE_SIZE,
  }
  const doctors = useApi(`find-doctors:${JSON.stringify(request)}`, (signal) =>
    fetchDoctors(request, signal),
  )

  return (
    <>
      <PageHeader title="Find a doctor" />
      <FilterBar>
        <Input
          label="Doctor's name"
          type="search"
          maxLength={100}
          value={search}
          onChange={(event) => {
            setSearch(event.target.value)
            if (filters.page !== '1') setFilters({})
          }}
        />
        <ClinicSelect
          value={filters.clinic}
          onChange={(clinic) => setFilters({ clinic, department: '' })}
        />
        <DepartmentSelect
          clinic={filters.clinic}
          value={filters.department}
          onChange={(department) => setFilters({ department })}
        />
        <Select
          label="Specialization"
          value={filters.specialization}
          onChange={(event) => setFilters({ specialization: event.target.value })}
        >
          <option value="">Any specialization</option>
          {specializations.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </Select>
        <Select
          label="Availability"
          value={filters.is_available}
          onChange={(event) => setFilters({ is_available: event.target.value })}
        >
          <option value="">Any</option>
          <option value="true">Accepting bookings</option>
          <option value="false">Not accepting bookings</option>
        </Select>
      </FilterBar>
      <AsyncContent {...doctors} onRetry={doctors.reload}>
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="No doctors match">Try fewer filters or another name.</EmptyState>
          ) : (
            <>
              <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {results.map((doctor) => (
                  <li key={doctor.id}>
                    <DoctorCard doctor={doctor} />
                  </li>
                ))}
              </ul>
              <Pagination
                page={request.page}
                pageSize={PAGE_SIZE}
                count={count}
                onChange={(page) => setFilters({ page: String(page) })}
              />
            </>
          )
        }
      </AsyncContent>
    </>
  )
}

function DoctorCard({ doctor }: { doctor: Doctor }) {
  return (
    <article className="flex h-full flex-col rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-semibold">{doctorName(doctor)}</h2>
      <p className="text-slate-700">{doctor.specialization}</p>
      <p className="mt-3 text-sm text-slate-600">
        {doctor.qualification}
        <br />
        {doctor.years_of_experience} years of experience
        <br />
        {doctor.department.name}, {doctor.clinic.name}
      </p>
      <p className="my-4">
        <StatusBadge status={doctor.is_available ? 'AVAILABLE' : 'UNAVAILABLE'} />
      </p>
      <div className="mt-auto flex items-center justify-between gap-3">
        <p className="font-semibold text-slate-900">{formatFee(doctor.consultation_fee)}</p>
        {doctor.is_available && (
          <LinkButton
            to={`/patient/doctors/${doctor.id}/book`}
            size="small"
            aria-label={`See times for ${doctorName(doctor)}`}
          >
            See times
          </LinkButton>
        )}
      </div>
    </article>
  )
}
