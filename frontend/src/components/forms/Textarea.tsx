import { useId, type ComponentProps } from 'react'
import Field from './Field'
import { controlClass, describedBy, type FieldProps } from './fieldStyles'

export default function Textarea({
  label,
  hint,
  error,
  isOptional,
  ...props
}: FieldProps & ComponentProps<'textarea'>) {
  const id = useId()
  return (
    <Field id={id} label={label} hint={hint} error={error} isOptional={isOptional}>
      <textarea
        id={id} rows={4}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, hint, error)}
        className={controlClass}
        {...props}
      />
    </Field>
  )
}
