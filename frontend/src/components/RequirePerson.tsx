import { useEffect, useMemo, useState } from "react"
import { Navigate, Outlet } from "react-router-dom"
import { ApiError, isRequestCancelled } from "../api/apiClient.ts"
import { getPerson } from "../api/personClient.ts"
import type { Person } from "../api/types.ts"
import { useAppliedFontPreference } from "../hooks/useAppliedFontPreference.ts"
import { useAppliedThemeColors } from "../hooks/useAppliedThemeColors.ts"
import { useAppliedThemePreference } from "../hooks/useAppliedThemePreference.ts"
import { clearSelectedPersonId, readSelectedPersonId } from "../selectedPerson.ts"
import { readAppearanceCache, writeAppearanceCache } from "../theme/appearanceCache.ts"
import { readThemeColorsOfPerson } from "../theme/themeColors.ts"
import { SelectedPersonContext } from "../contexts/selectedPersonContext.ts"
import { AppLoadingSkeleton } from "./AppLoadingSkeleton.tsx"
import {
  personCheckForFailedRequest,
  screenForPersonCheck,
  shouldForgetSelectedPerson,
  type PersonCheck,
} from "./requirePersonScreen.ts"
import { ServerUnreachableScreen } from "./ServerUnreachableScreen.tsx"

// Wraps the pages that act for one person. It sends the visitor to the home
// page when no profile was picked, or when the server says the stored id is
// not a person (404 or 422), because every API call would otherwise fail with
// "person not found". The stored id is cleared in the second case so the home
// page shows the current profiles. When the server gives no answer at all
// (timeout, network down, 5xx) the stored id is kept and
// `ServerUnreachableScreen` offers Retry, so a slow server never logs the
// person out. The loaded person is shared with every page below
// through `SelectedPersonContext`, together with `setPerson`, so a settings
// save replaces the one copy every screen reads. The person's color theme,
// chosen colors and font are applied here too, so they cover every page that
// belongs to a person and a change saved on the settings page takes effect at
// once. While the person is still loading, the look saved the last time they
// were here (`appearanceCache.ts`) is applied instead, so the page does not
// show the built-in look for a moment and then change. While the server has
// not answered, `AppLoadingSkeleton` is on screen, so a slow server shows
// that the app is working and not an empty window (`screenForPersonCheck`
// decides which of the four screens applies).
export function RequirePerson() {
  const selectedPersonId = readSelectedPersonId()
  const [personCheck, setPersonCheck] = useState<PersonCheck>("checking")
  const [person, setPerson] = useState<Person | null>(null)

  // Bumped by the Retry button, so the check below runs again for the same id.
  const [checkAttempt, setCheckAttempt] = useState(0)

  useEffect(() => {
    if (selectedPersonId === null) {
      return
    }
    const abortController = new AbortController()
    getPerson(selectedPersonId, abortController.signal)
      .then((loadedPerson) => {
        setPerson(loadedPerson)
        setPersonCheck("confirmed")
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        const statusCode = error instanceof ApiError ? error.statusCode : null
        const failedCheck = personCheckForFailedRequest(statusCode)
        if (shouldForgetSelectedPerson(failedCheck)) {
          clearSelectedPersonId()
        }
        setPersonCheck(failedCheck)
      })
    return () => {
      abortController.abort()
    }
  }, [selectedPersonId, checkAttempt])

  const retryPersonCheck = () => {
    setPersonCheck("checking")
    setCheckAttempt((attempt) => attempt + 1)
  }

  const cachedAppearance = useMemo(() => readAppearanceCache(selectedPersonId), [selectedPersonId])
  useAppliedThemePreference(person?.theme_preference ?? cachedAppearance?.themePreference ?? null)
  useAppliedFontPreference(person?.font_preference ?? cachedAppearance?.fontPreference ?? null)
  useAppliedThemeColors(person === null ? (cachedAppearance?.themeColors ?? null) : readThemeColorsOfPerson(person))

  useEffect(() => {
    if (person !== null) {
      writeAppearanceCache(person)
    }
  }, [person])

  const screen = screenForPersonCheck({ selectedPersonId, personCheck, hasLoadedPerson: person !== null })
  if (screen === "go_to_home_page") {
    return <Navigate to="/" replace />
  }
  if (screen === "show_server_unreachable") {
    return <ServerUnreachableScreen onRetry={retryPersonCheck} />
  }
  // `person === null` cannot be true for "show_page"; the test narrows the type.
  if (screen === "show_loading" || person === null) {
    return <AppLoadingSkeleton label="Loading your profile" />
  }
  return (
    <SelectedPersonContext.Provider value={{ person, replaceSelectedPerson: setPerson }}>
      <Outlet />
    </SelectedPersonContext.Provider>
  )
}
