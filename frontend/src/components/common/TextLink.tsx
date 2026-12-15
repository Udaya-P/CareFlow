import { Link } from 'react-router'

export default function TextLink({ to, children }: { to: string; children: string }) {
  return (
    <Link to={to} className="font-medium text-teal-800 hover:underline">
      {children}
    </Link>
  )
}
