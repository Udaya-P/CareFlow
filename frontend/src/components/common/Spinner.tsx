import { LoaderCircle } from 'lucide-react'

export default function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <p role="status" className="flex items-center justify-center gap-3 py-12 text-slate-600">
      <LoaderCircle aria-hidden className="size-5 animate-spin text-teal-700" />
      {label}
    </p>
  )
}
