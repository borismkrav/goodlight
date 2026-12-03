import { motion } from "motion/react"
import { ApertureLoader } from "./ApertureLoader.tsx"
import { LOADING_FEEDBACK_FADE_IN } from "./loadingFeedback.ts"

// The app icon in the middle of an empty window, shown while the browser loads
// the file for a page that is fetched on demand (the home page carries its
// animated canvas code in a separate file). It is the fallback of the app's
// `Suspense`; with `null` there, a slow connection shows a blank window until the
// file arrives. The icon lights its blades in turn, as in a session that is still
// working, and stays still when the visitor asked for reduced motion.
export function RouteLoadingScreen() {
  return (
    <motion.div
      role="status"
      aria-label="Loading GoodLight"
      initial={LOADING_FEEDBACK_FADE_IN.initial}
      animate={LOADING_FEEDBACK_FADE_IN.animate}
      transition={LOADING_FEEDBACK_FADE_IN.transition}
      className="flex min-h-screen items-center justify-center bg-surface-container-lowest"
    >
      <ApertureLoader sizePixels={48} />
    </motion.div>
  )
}
