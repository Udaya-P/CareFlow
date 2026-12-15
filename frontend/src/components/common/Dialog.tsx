import { X } from 'lucide-react'
import { useEffect, useId, useRef, type ReactNode } from 'react'

interface Props {
  title: string
  onClose: () => void
  children: ReactNode
  /** Keep the dialog open while a request is running. */
  isBusy?: boolean
  /** A drawer opens against the left edge. Used for the mobile menu. */
  placement?: 'center' | 'left'
}

const placements = {
  center: 'm-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-lg rounded-xl',
  left: 'm-0 h-dvh max-h-dvh w-72 max-w-[85vw]',
}

/** A modal dialog. Mount it to open it. The browser traps and restores focus. */
export default function Dialog({ title, onClose, children, isBusy = false, placement = 'center' }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        // React controls whether the dialog is open.
        event.preventDefault()
        if (!isBusy) onClose()
      }}
      className={`overflow-y-auto bg-white p-6 shadow-xl backdrop:bg-slate-900/50 ${placements[placement]}`}
    >
      <div className="mb-4 flex items-start justify-between gap-4">
        <h2 id={titleId} className="text-xl font-semibold">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          disabled={isBusy}
          aria-label="Close"
          className="-m-1 rounded p-1 text-slate-500 hover:text-slate-900"
        >
          <X aria-hidden className="size-5" />
        </button>
      </div>
      {children}
    </dialog>
  )
}
