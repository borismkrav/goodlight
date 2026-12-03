import { AnimatePresence, motion } from "motion/react"
import { useEffect, useRef, type ReactNode } from "react"
import { useLocation, useOutlet } from "react-router-dom"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

// The one place that sets how every screen fades in and out. Change the
// duration here and all routes that use `PageTransitionLayout` follow.
const PAGE_FADE_DURATION_SECONDS = MOTION_DURATION_MEDIUM_SECONDS

// Screens that share a key stay mounted while the visitor moves between them.
// The onboarding steps share one, because `OnboardingLayout` holds the answers
// in state and a key that changed per step would wipe them. The app's pages
// share one, because `AppLayout` holds the sidebar and the session panel,
// which must not reset on every page. `AppLayout` fades its own pages inside.
// Every route under `AppLayout` in `App.tsx` needs its prefix in
// `APP_PATH_PREFIXES`. A missing one gives that page its own key, so moving to
// it unmounts `AppLayout` and builds a new sidebar and session panel: the plan
// list opens again after it was collapsed, and the open session is lost.
// The settings pages share one key for the same reason: `SettingsLayout`
// holds the settings sidebar and remembers which page "Back to App" returns to.
const ONBOARDING_PATH_PREFIX = "/onboarding"
const ONBOARDING_SCREEN_KEY = "onboarding"
const SETTINGS_PATH_PREFIX = "/settings"
const SETTINGS_SCREEN_KEY = "settings"
const APP_PATH_PREFIXES = ["/plans", "/contacts", "/gear"]
const APP_SCREEN_KEY = "app"

function screenKeyFor(pathname: string): string {
  if (pathname.startsWith(ONBOARDING_PATH_PREFIX)) {
    return ONBOARDING_SCREEN_KEY
  }
  if (pathname.startsWith(SETTINGS_PATH_PREFIX)) {
    return SETTINGS_SCREEN_KEY
  }
  const isAppPage = APP_PATH_PREFIXES.some((appPathPrefix) => pathname.startsWith(appPathPrefix))
  if (isAppPage) {
    return APP_SCREEN_KEY
  }
  return pathname
}

type FadingScreenProps = {
  // A new key fades the old screen out and the new one in.
  screenKey: string
  children: ReactNode
}

// Fades the current screen out, then fades the next one in, whenever
// `screenKey` changes. The children are captured inside `motion.div`, so
// `AnimatePresence` can keep the old screen mounted while it fades out after
// the URL has already changed. Without that, React Router would swap the
// screen at once and no fade-out could play. When the visitor asks the
// operating system for reduced motion, the fade is skipped.
export function FadingScreen({ screenKey, children }: FadingScreenProps) {
  const fadeDurationSeconds = useDurationSecondsUnlessReducedMotion(PAGE_FADE_DURATION_SECONDS)
  // The first screen after a page load appears at once, with no fade-in.
  // `<AnimatePresence initial={false}>` would do that, but it also switches
  // off the first animation of every motion component inside that screen, such
  // as `ApertureLoader`, which then never moves. So the skip is set on the
  // screen's own `motion.div` instead.
  const isFirstScreen = useRef(true)
  useEffect(() => {
    isFirstScreen.current = false
  }, [])

  return (
    <AnimatePresence mode="popLayout">
      <motion.div
        key={screenKey}
        initial={isFirstScreen.current ? false : { opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: fadeDurationSeconds, ease: MOTION_EASE_STANDARD }}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  )
}

// Layout route that fades between the top-level screens: the landing page,
// onboarding, and the app. `useOutlet()` returns the element for the matched
// child route.
export function PageTransitionLayout() {
  const location = useLocation()
  const currentScreen = useOutlet()
  return <FadingScreen screenKey={screenKeyFor(location.pathname)}>{currentScreen}</FadingScreen>
}
