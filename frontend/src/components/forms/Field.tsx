import type { ReactNode } from 'react'
import type { FieldProps } from './fieldStyles'

interface Props extends FieldProps {
  id: string
  children: ReactNode
}

/** The label, hint and error around a form control. */
export default function Field({ id, label, hint, error, isOptional, children }: Props) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-700">
        {label}
        {isOptional && <span className="font-normal text-slate-500"> (optional)</span>}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 text-sm text-red-700">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-hint`} className="mt-1.5 text-sm text-slate-500">
            {hint}
          </p>
        )
      )}
    </div>
  )
}
