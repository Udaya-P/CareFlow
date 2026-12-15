import { useId, type ComponentProps } from 'react'
import Field from './Field'
import { controlClass, describedBy, type FieldProps } from './fieldStyles'

export default function Select({
  label,
  hint,
  error,
  isOptional,
  ...props
}: FieldProps & ComponentProps<'select'>) {
  const id = useId()
  return (
    <Field id={id} label={label} hint={hint} error={error} isOptional={isOptional}>
      <select
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, hint, error)}
        className={controlClass}
        {...props}
      />
    </Field>
  )
}
