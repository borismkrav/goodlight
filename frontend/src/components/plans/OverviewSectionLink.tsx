import { Link } from "react-router-dom"
import { MaterialIcon } from "../MaterialIcon.tsx"

type OverviewSectionLinkProps = {
  to: string
  label: string
}

// The amber text link with an arrow that ends an Overview section and opens the
// tab that holds the full version, such as "View timeline →". One component
// gives every Overview section that links to a tab the same link.
export function OverviewSectionLink({ to, label }: OverviewSectionLinkProps) {
  return (
    <Link
      to={to}
      className="inline-flex w-fit items-center gap-1 text-label-lg font-medium text-primary transition-colors hover:text-primary-fixed-dim"
    >
      <span>{label}</span>
      <MaterialIcon size="sm" name="arrow_forward" />
    </Link>
  )
}
