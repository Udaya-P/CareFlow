export const controlClass =
  'block min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 disabled:bg-slate-100 disabled:text-slate-500 aria-invalid:border-red-600'

export interface FieldProps {
  label: string
  hint?: string
  error?: string
  /** Adds "(optional)" to the label. */
  isOptional?: boolean
}

export const describedBy = (id: string, hint?: string, error?: string) =>
  error ? `${id}-error` : hint ? `${id}-hint` : undefined
