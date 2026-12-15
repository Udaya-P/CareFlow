import type { SubmitEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import Button from '../../components/common/Button'
import ErrorMessage from '../../components/common/ErrorMessage'
import Spinner from '../../components/common/Spinner'
import Input from '../../components/forms/Input'
import AuthCard from '../../components/layout/AuthCard'
import { useAuth } from '../../context/auth'
import { useMutation } from '../../hooks/useMutation'
import { pathAfterLogin } from '../../routes/access'

const notices = {
  expiry: 'Your session has ended. Log in again to continue.',
  'password-change': 'Your password has changed. Log in with the new one.',
  logout: 'You are logged out.',
}

export default function LoginPage() {
  const { status, user, endedBy, login } = useAuth()
  const { state } = useLocation()
  const { run, isPending, error } = useMutation()

  if (status === 'loading') return <Spinner />
  if (user) {
    const requested = (state as { from?: string } | null)?.from
    return <Navigate to={pathAfterLogin(user.role, requested)} replace />
  }

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void run(() => login(String(form.get('username')), String(form.get('password'))))
  }

  return (
    <AuthCard title="Log in">
      <form onSubmit={submit} className="space-y-5">
        {endedBy && !error && (
          <p role="status" className="rounded-lg bg-slate-100 px-4 py-3">
            {notices[endedBy]}
          </p>
        )}
        {error && <ErrorMessage error={error} />}
        <Input label="Username" name="username" autoComplete="username" required />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        <Button type="submit" isLoading={isPending} className="w-full">
          Log in
        </Button>
      </form>
      <p className="mt-6 text-slate-600">
        New patient?{' '}
        <Link to="/register" className="font-medium text-teal-800 underline">
          Create an account
        </Link>
      </p>
    </AuthCard>
  )
}
