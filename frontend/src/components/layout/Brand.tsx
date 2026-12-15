import { Link } from 'react-router'

export default function Brand({ to = '/' }: { to?: string }) {
  return (
    <Link to={to} className="text-xl font-semibold tracking-tight text-teal-800">
      CareFlow
    </Link>
  )
}
