import LinkButton from '../../components/common/LinkButton'
import MessagePage from '../../components/layout/MessagePage'
import { useAuth } from '../../context/auth'
import { homePaths } from '../../routes/access'

export default function UnauthorizedPage() {
  const { user } = useAuth()
  return (
    <MessagePage
      title="This page is not for your account"
      action={
        <LinkButton to={user ? homePaths[user.role] : '/login'}>
          {user ? 'Go to your dashboard' : 'Log in'}
        </LinkButton>
      }
    >
      Your role does not include this part of CareFlow.
    </MessagePage>
  )
}
