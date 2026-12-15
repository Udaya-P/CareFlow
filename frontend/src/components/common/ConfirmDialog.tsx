import type { ReactNode } from 'react'
import type { ApiError } from '../../utils/errors'
import Button from './Button'
import Dialog from './Dialog'
import ErrorMessage from './ErrorMessage'

interface Props {
  title: string
  children: ReactNode
  confirmLabel: string
  cancelLabel?: string
  isDanger?: boolean
  isPending?: boolean
  error?: ApiError | null
  onConfirm: () => void
  onClose: () => void
}

export default function ConfirmDialog({
  title,
  children,
  confirmLabel,
  cancelLabel = 'Go back',
  isDanger = false,
  isPending = false,
  error,
  onConfirm,
  onClose,
}: Props) {
  return (
    <Dialog title={title} onClose={onClose} isBusy={isPending}>
      <div className="space-y-4">
        <div className="space-y-2">{children}</div>
        {error && <ErrorMessage error={error} />}
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="secondary" onClick={onClose} disabled={isPending}>
            {cancelLabel}
          </Button>
          <Button
            variant={isDanger ? 'danger' : 'primary'}
            onClick={onConfirm}
            isLoading={isPending}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Dialog>
  )
}
