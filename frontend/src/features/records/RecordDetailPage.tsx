import { useParams } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import { useApi } from '../../hooks/useApi'
import { fetchRecord } from '../../services/recordService'
import RecordDetails from './RecordDetails'

export default function RecordDetailPage() {
  const { id = '' } = useParams()
  const record = useApi(`record:${id}`, (signal) => fetchRecord(id, signal))
  const patient = record.data?.patient
  return (
    <>
      <PageHeader
        title="Medical record"
        actions={
          patient && (
            <LinkButton to={`/doctor/records?patient=${patient.id}`} variant="secondary">
              All records for {patient.name}
            </LinkButton>
          )
        }
      />
      <AsyncContent data={record.data} error={record.error} onRetry={record.reload}>
        {(details) => <RecordDetails record={details} />}
      </AsyncContent>
    </>
  )
}
