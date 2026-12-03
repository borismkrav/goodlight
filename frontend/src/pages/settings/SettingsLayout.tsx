import { useState } from "react"
import { Link, NavLink, useLocation, useOutlet } from "react-router-dom"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { FadingScreen } from "../../components/PageTransition.tsx"
import { RouteErrorBoundary } from "../../components/ScreenErrorBoundary.tsx"
import { PersonAvatar } from "../../components/profiles/PersonAvatar.tsx"
import { fullNameOf, profileSummaryOf } from "../../components/profiles/profileLabels.ts"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { TruncatedText } from "../../components/TruncatedText.tsx"
import { returnPathFromNavigationState } from "./settingsNavigation.ts"

type SettingsPageLink = {
  path: string
  label: string
  iconName: string
}

const settingsPageLinks: SettingsPageLink[] = [
  { path: "/settings/personal", label: "My Profile", iconName: "person" },
  { path: "/settings/appearance", label: "Appearance", iconName: "palette" },
  { path: "/settings/agent", label: "Agent", iconName: "auto_awesome" },
]

const activeLinkClassName =
  "bg-primary-container font-medium text-on-primary-container ring-1 ring-primary-container/30"
const inactiveLinkClassName = "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"

// Layout route of the settings pages. It replaces the app's sidebar and session
// panel with a settings sidebar: "Back to App", one link per settings page,
// and the signed-in person at the bottom. Below a landscape tablet (840px) the
// sidebar has no room beside the page, so the same links are a bar across the
// top, with the pages scrolling sideways when they do not all fit. The layout
// stays mounted while the person moves between settings pages, because `PageTransition.tsx` gives
// every `/settings` path one screen key. That is how it keeps the page
// "Back to App" returns to: it reads it from the navigation state once, when
// settings opens, and the later moves between settings pages carry no state.
export function SettingsLayout() {
  const location = useLocation()
  const currentSettingsPage = useOutlet()
  const person = useSelectedPerson()
  const [returnPath] = useState(() => returnPathFromNavigationState(location.state))
  const profileSummary = profileSummaryOf(person)

  return (
    <div className="min-h-screen bg-surface-container-lowest text-on-surface antialiased">
      <aside className="fixed top-0 left-0 layer-sidebar hidden h-full w-64 flex-col justify-between border-r border-surface-container-high bg-surface-container-lowest px-4 py-6 window-expanded:flex">
        <div className="flex flex-col gap-6">
          <Link
            to={returnPath}
            className="flex items-center gap-2 rounded-shape-sm px-3 py-2 text-on-surface-variant transition-all hover:bg-surface-container hover:text-on-surface"
          >
            <MaterialIcon size="md" name="arrow_back" />
            <span className="text-label-lg">Back to App</span>
          </Link>
          <div className="px-3">
            <h1 className="text-title-lg font-semibold text-on-surface">Settings</h1>
          </div>
          <nav aria-label="Settings pages" className="mt-2 flex flex-col gap-1">
            {settingsPageLinks.map((settingsPageLink) => (
              <NavLink
                key={settingsPageLink.path}
                to={settingsPageLink.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-shape-sm px-3 py-3 transition-colors ${isActive ? activeLinkClassName : inactiveLinkClassName}`
                }
              >
                <MaterialIcon size="md" name={settingsPageLink.iconName} />
                <span className="text-label-lg">{settingsPageLink.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-3 rounded-shape-md bg-surface-container-low p-2">
          <PersonAvatar person={person} />
          <div className="flex min-w-0 flex-1 flex-col">
            <TruncatedText text={fullNameOf(person)} className="text-label-lg text-on-surface" />
            {profileSummary === "" ? null : (
              <TruncatedText text={profileSummary} className="text-label-md text-on-surface-variant" />
            )}
          </div>
        </div>
      </aside>
      <header className="flex flex-col gap-2 border-b border-surface-container-high px-layout-margin pt-4 window-expanded:hidden">
        <div className="flex items-center justify-between gap-3">
          <Link
            to={returnPath}
            className="flex h-control-md items-center gap-2 rounded-shape-sm px-3 text-on-surface-variant transition-all hover:bg-surface-container hover:text-on-surface"
          >
            <MaterialIcon size="md" name="arrow_back" />
            <span className="text-label-lg">Back to App</span>
          </Link>
          <span className="text-title-lg font-semibold text-on-surface">Settings</span>
        </div>
        <nav aria-label="Settings pages" className="-mx-1 flex gap-1 overflow-x-auto pb-2">
          {settingsPageLinks.map((settingsPageLink) => (
            <NavLink
              key={settingsPageLink.path}
              to={settingsPageLink.path}
              className={({ isActive }) =>
                `flex h-control-md shrink-0 items-center gap-2 rounded-shape-sm px-3 transition-colors ${isActive ? activeLinkClassName : inactiveLinkClassName}`
              }
            >
              <MaterialIcon size="md" name={settingsPageLink.iconName} />
              <span className="text-label-lg">{settingsPageLink.label}</span>
            </NavLink>
          ))}
        </nav>
      </header>
      <div className="min-h-screen window-expanded:pl-64">
        <FadingScreen screenKey={location.pathname}>
          <RouteErrorBoundary placement="inside_page" message="This settings page could not be shown.">
            {currentSettingsPage}
          </RouteErrorBoundary>
        </FadingScreen>
      </div>
    </div>
  )
}
