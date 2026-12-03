import { useLocation, useOutlet } from "react-router-dom"
import { AppShell } from "./AppShell.tsx"
import { SessionPanelProvider } from "./sessions/SessionPanelProvider.tsx"
import { FadingScreen } from "./PageTransition.tsx"
import { RouteErrorBoundary } from "./ScreenErrorBoundary.tsx"
import { stripPlanSectionFromPathname } from "./plans/planSections.ts"

// Layout route of the app's pages. The sidebar and the session panel are
// rendered once here and stay mounted while the user moves between pages, so
// the open session and the reply being typed are kept. Only the page in the
// middle fades from one route to the next. A plan's tabs share the plan's fade
// key, because the plan page fades its tabs itself and keeps its title and hero
// still. A page that throws while it draws shows a message in its place, so the
// sidebar and the session panel stay usable.
export function AppLayout() {
  const location = useLocation()
  const currentPage = useOutlet()
  return (
    <SessionPanelProvider>
      <AppShell>
        <FadingScreen screenKey={stripPlanSectionFromPathname(location.pathname)}>
          <RouteErrorBoundary placement="inside_page" message="This page could not be shown.">
            {currentPage}
          </RouteErrorBoundary>
        </FadingScreen>
      </AppShell>
    </SessionPanelProvider>
  )
}
