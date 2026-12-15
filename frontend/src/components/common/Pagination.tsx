import Button from './Button'

interface Props {
  page: number
  pageSize: number
  count: number
  onChange: (page: number) => void
}

export default function Pagination({ page, pageSize, count, onChange }: Props) {
  const pages = Math.ceil(count / pageSize)
  if (pages <= 1) return null
  return (
    <nav aria-label="Pages" className="mt-4 flex items-center justify-between gap-4">
      <Button
        variant="secondary"
        size="small"
        disabled={page <= 1}
        onClick={() => onChange(page - 1)}
      >
        Previous
      </Button>
      <p className="text-sm text-slate-600">
        Page {page} of {pages} ({count} in total)
      </p>
      <Button
        variant="secondary"
        size="small"
        disabled={page >= pages}
        onClick={() => onChange(page + 1)}
      >
        Next
      </Button>
    </nav>
  )
}
