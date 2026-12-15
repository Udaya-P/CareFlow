import { CircleAlert, CircleCheck, X } from 'lucide-react'
import { useCallback, useRef, useState, type ReactNode } from 'react'
import { ToastContext, type ShowToast } from './toast'

interface Toast {
  id: number
  message: string
  tone: 'success' | 'error'
}

const VISIBLE_MS = 6000

export default function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(1)

  const dismiss = (id: number) =>
    setToasts((current) => current.filter((toast) => toast.id !== id))

  const show = useCallback<ShowToast>((message, tone = 'success') => {
    const id = nextId.current++
    setToasts((current) => [...current.slice(-2), { id, message, tone }])
    window.setTimeout(() => dismiss(id), VISIBLE_MS)
  }, [])

  return (
    <ToastContext value={show}>
      {children}
      <div
        role="status"
        className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex flex-col items-end gap-2"
      >
        {toasts.map(({ id, message, tone }) => (
          <div
            key={id}
            className="pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg bg-slate-900 p-4 text-sm text-white shadow-lg"
          >
            {tone === 'success' ? (
              <CircleCheck aria-hidden className="size-5 shrink-0 text-teal-300" />
            ) : (
              <CircleAlert aria-hidden className="size-5 shrink-0 text-red-300" />
            )}
            <p className="grow">{message}</p>
            <button
              type="button"
              onClick={() => dismiss(id)}
              aria-label="Dismiss message"
              className="rounded text-slate-300 hover:text-white"
            >
              <X aria-hidden className="size-5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext>
  )
}
