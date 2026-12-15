import Button from '../../components/common/Button'
import MessagePage from '../../components/layout/MessagePage'

/** Shown when a page fails to load or render. The error itself is never shown. */
export default function CrashPage() {
  return (
    <MessagePage
      title="This page could not be shown"
      action={<Button onClick={() => window.location.reload()}>Reload the page</Button>}
    >
      Reloading usually fixes it. Nothing you already saved is lost.
    </MessagePage>
  )
}
