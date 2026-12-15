import { useEffect } from 'react'
import { useBlocker } from 'react-router'

let isUnsaved = false

/** Used by logout, which ends the page without navigating first. */
export const confirmDiscard = () =>
  !isUnsaved || window.confirm('You have unsaved changes. Log out and lose them?')

/** Ask before leaving the page while `hasChanges` is true. */
export function useUnsavedChanges(hasChanges: boolean) {
  useEffect(() => {
    if (!hasChanges) return
    isUnsaved = true
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => {
      isUnsaved = false
      window.removeEventListener('beforeunload', warn)
    }
  }, [hasChanges])

  return useBlocker(hasChanges)
}
