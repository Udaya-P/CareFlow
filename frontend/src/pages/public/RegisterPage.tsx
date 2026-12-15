import type { SubmitEvent } from 'react'
import { Link, Navigate } from 'react-router'
import Button from '../../components/common/Button'
import ErrorMessage from '../../components/common/ErrorMessage'
import Input from '../../components/forms/Input'
import AuthCard from '../../components/layout/AuthCard'
import { useAuth } from '../../context/auth'
import { useMutation } from '../../hooks/useMutation'
import { homePaths } from '../../routes/access'
import type { RegistrationInput } from '../../types/api'

export default function RegisterPage() {
  const { user, register } = useAuth()
  const { run, isPending, error } = useMutation()

  if (user) return <Navigate to={homePaths[user.role]} replace />

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = Object.fromEntries(new FormData(event.currentTarget))
    void run(() => register(form as unknown as RegistrationInput))
  }
  const fieldError = (name: keyof RegistrationInput) => error?.fields[name]

  return (
    <AuthCard title="Create a patient account">
      <form onSubmit={submit} className="space-y-5">
        {error && <ErrorMessage error={error} />}
        <div className="grid gap-5 sm:grid-cols-2">
          <Input
            label="First name"
            name="first_name"
            autoComplete="given-name"
            maxLength={150}
            required
            error={fieldError('first_name')}
          />
          <Input
            label="Last name"
            name="last_name"
            autoComplete="family-name"
            maxLength={150}
            required
            error={fieldError('last_name')}
          />
        </div>
        <Input
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          error={fieldError('email')}
        />
        <Input
          label="Phone number"
          name="phone_number"
          type="tel"
          autoComplete="tel"
          maxLength={20}
          required
          error={fieldError('phone_number')}
        />
        <Input
          label="Username"
          name="username"
          autoComplete="username"
          maxLength={150}
          required
          hint="You will use this to log in."
          error={fieldError('username')}
        />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          hint="At least 8 characters, and not only numbers."
          error={fieldError('password')}
        />
        <Input
          label="Confirm password"
          name="confirm_password"
          type="password"
          autoComplete="new-password"
          required
          error={fieldError('confirm_password')}
        />
        <Button type="submit" isLoading={isPending} className="w-full">
          Create account
        </Button>
      </form>
      <p className="mt-6 text-slate-600">
        Already registered, or a member of staff?{' '}
        <Link to="/login" className="font-medium text-teal-800 underline">
          Log in
        </Link>
      </p>
    </AuthCard>
  )
}
