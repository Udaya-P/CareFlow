import { Link, useSearchParams } from 'react-router'

/** Links between views of one page, chosen by the `view` query parameter. */
export default function ViewTabs({ views }: { views: [value: string, label: string][] }) {
  const [params] = useSearchParams()
  const current = params.get('view') ?? views[0][0]
  return (
    <nav aria-label="View" className="mb-6 flex gap-6 border-b border-slate-200">
      {views.map(([value, label]) => (
        <Link
          key={value}
          to={{ search: value === views[0][0] ? '' : `?view=${value}` }}
          aria-current={value === current ? 'page' : undefined}
          className="-mb-px flex min-h-11 items-center border-b-2 border-transparent font-medium text-slate-600 hover:text-slate-900 aria-[current=page]:border-teal-700 aria-[current=page]:text-teal-900"
        >
          {label}
        </Link>
      ))}
    </nav>
  )
}
