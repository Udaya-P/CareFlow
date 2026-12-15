import Button from '../../components/common/Button'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { markAllRead } from '../../services/notificationService'

export default function MarkAllReadButton() {
  const { run, isPending } = useMutation()
  const showToast = useToast()
  return (
    <Button
      variant="secondary"
      size="small"
      isLoading={isPending}
      onClick={async () => {
        const result = await run(markAllRead)
        if (result && !result.ok) showToast(result.error.message, 'error')
      }}
    >
      Mark all as read
    </Button>
  )
}
