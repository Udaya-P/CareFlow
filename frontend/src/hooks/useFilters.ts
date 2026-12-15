import { useSearchParams } from 'react-router'

/** Filters kept in the URL, so links, reloads and the back button keep them. */
export function useFilters<T extends Record<string, string>>(defaults: T) {
  const [params, setParams] = useSearchParams()
  const filters = Object.fromEntries(
    Object.entries(defaults).map(([name, fallback]) => [name, params.get(name) ?? fallback]),
  ) as T

  const setFilters = (changes: Partial<T>) =>
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous)
        // Page 3 of the old results means nothing for the new ones.
        next.delete('page')
        for (const [name, value] of Object.entries(changes)) {
          if (value === defaults[name]) next.delete(name)
          else next.set(name, String(value))
        }
        return next
      },
      { replace: true },
    )

  return [filters, setFilters] as const
}
