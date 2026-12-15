import Select from '../components/forms/Select'
import { useClinics, useDepartments, useDoctorOptions } from '../hooks/useDirectory'
import { doctorName } from '../utils/format'

interface OptionProps {
  value: string
  onChange: (value: string) => void
}

export function ClinicSelect({ value, onChange }: OptionProps) {
  const clinics = useClinics()
  return (
    <Select label="Clinic" value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">All clinics</option>
      {clinics.data?.map(({ id, name }) => (
        <option key={id} value={id}>
          {name}
        </option>
      ))}
    </Select>
  )
}

export function DepartmentSelect({ clinic, value, onChange }: OptionProps & { clinic: string }) {
  const departments = useDepartments(clinic)
  return (
    <Select
      label="Department"
      value={value}
      disabled={!clinic}
      hint={clinic ? undefined : 'Choose a clinic first.'}
      onChange={(event) => onChange(event.target.value)}
    >
      <option value="">All departments</option>
      {departments.data?.map(({ id, name }) => (
        <option key={id} value={id}>
          {name}
        </option>
      ))}
    </Select>
  )
}

interface DoctorSelectProps extends OptionProps {
  clinic: string
  department?: string
}

export function DoctorSelect({ clinic, department, value, onChange }: DoctorSelectProps) {
  const doctors = useDoctorOptions(clinic, department)
  return (
    <Select label="Doctor" value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">All doctors</option>
      {doctors.data?.map((doctor) => (
        <option key={doctor.id} value={doctor.id}>
          {doctorName(doctor)} – {doctor.department.name}
          {clinic ? '' : `, ${doctor.clinic.name}`}
        </option>
      ))}
    </Select>
  )
}
