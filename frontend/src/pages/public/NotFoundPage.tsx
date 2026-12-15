import LinkButton from '../../components/common/LinkButton'
import MessagePage from '../../components/layout/MessagePage'

export default function NotFoundPage() {
  return (
    <MessagePage title="Page not found" action={<LinkButton to="/">Go to the start page</LinkButton>}>
      The address may be wrong, or the page may have moved.
    </MessagePage>
  )
}
