import type { SubmitEvent } from 'react'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import DescriptionList from '../../components/common/DescriptionList'
import ErrorMessage from '../../components/common/ErrorMessage'
import PageHeader from '../../components/common/PageHeader'
import Input from '../../components/forms/Input'
import { roleLabels } from '../../components/layout/navigation'
import { useAuth, useCurrentUser } from '../../context/auth'
import { useMutation } from '../../hooks/useMutation'
import { changePassword } from '../../services/authService'

export default function AccountPage() {
  const user = useCurrentUser()
  const { logout } = useAuth()
  const { run, isPending, error } = useMutation()

  const submit = async (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const read = (name: string) => String(form.get(name))
    const result = await run(() =>
      changePassword({
        old_password: read('old_password'),
        new_password: read('new_password'),
        confirm_password: read('confirm_password'),
      }),
    )
    // The backend ends every session when the password changes.
    if (result?.ok) logout('password-change')
  }

  return (
    <>
      <PageHeader title="Account" />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Card title="Your details">
          <DescriptionList
            items={[
              ['Name', `${user.first_name} ${user.last_name}`.trim()],
              ['Username', user.username],
              ['Email', user.email],
              ['Phone number', user.phone_number],
              ['Role', roleLabels[user.role]],
              ['Clinic', user.profile?.clinic?.name],
              ['Department', user.profile?.department?.name],
            ]}
          />
          <p className="mt-6 text-sm text-slate-600">
            To correct these details, contact an administrator.
          </p>
        </Card>
        <Card title="Change password">
          <form onSubmit={submit} className="space-y-5">
            {error && <ErrorMessage error={error} />}
            <Input
              label="Current password"
              name="old_password"
              type="password"
              autoComplete="current-password"
              required
              error={error?.fields.old_password}
            />
            <Input
              label="New password"
              name="new_password"
              type="password"
              autoComplete="new-password"
              required
              hint="At least 8 characters, and not only numbers."
              error={error?.fields.new_password}
            />
            <Input
              label="Confirm new password"
              name="confirm_password"
              type="password"
              autoComplete="new-password"
              required
              error={error?.fields.confirm_password}
            />
            <p className="text-sm text-slate-600">
              You will be logged out everywhere and will need the new password.
            </p>
            <Button type="submit" isLoading={isPending}>
              Change password
            </Button>
          </form>
        </Card>
      </div>
    </>
  )
}
