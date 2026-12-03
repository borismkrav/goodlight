import { motion, useReducedMotion } from "motion/react"
import Skeleton from "react-loading-skeleton"
import { LOADING_FEEDBACK_FADE_IN } from "./loadingFeedback.ts"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "./pageWidth.ts"
import { SlowLoadingMessage } from "./SlowLoadingMessage.tsx"

// How many grey cards fill the page. The number only fills the grid; the real
// cards come from the page once the profile is known.
const PLACEHOLDER_CARD_COUNT = 6

type AppLoadingSkeletonProps = {
  // What a screen reader says while this is on screen, such as "Loading your
  // profile".
  label: string
}

// The grey outline of an app page, drawn while `RequirePerson` waits for the
// server to say who the profile is. Nothing here comes from the person, so it
// can draw before the answer arrives: a title, a line of text and a grid of
// cards (one per row on a phone, two from a tablet, three on a desktop), laid
// out on the same page container the real pages use. Without it a slow server
// leaves a completely empty window. After a few seconds of waiting, or at once
// when the browser is offline, a sentence above the title says so. The sweep of
// light across the grey shapes stops when the visitor has asked the operating
// system for reduced motion.
export function AppLoadingSkeleton({ label }: AppLoadingSkeletonProps) {
  const prefersReducedMotion = useReducedMotion()
  const isSweepAnimated = !prefersReducedMotion
  const placeholderCardNumbers = Array.from({ length: PLACEHOLDER_CARD_COUNT }, (_, cardIndex) => cardIndex)
  return (
    <motion.div
      role="status"
      aria-label={label}
      initial={LOADING_FEEDBACK_FADE_IN.initial}
      animate={LOADING_FEEDBACK_FADE_IN.animate}
      transition={LOADING_FEEDBACK_FADE_IN.transition}
      className="min-h-screen bg-surface-container-lowest px-layout-margin py-8"
    >
      <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} flex flex-col gap-6`}>
        <SlowLoadingMessage />
        <Skeleton width="40%" height="2.5rem" enableAnimation={isSweepAnimated} />
        <Skeleton width="65%" height="1.25rem" enableAnimation={isSweepAnimated} />
        <div className="layout-grid *:col-span-4">
          {placeholderCardNumbers.map((cardNumber) => (
            <div key={cardNumber}>
              <Skeleton height="10rem" borderRadius="0.75rem" enableAnimation={isSweepAnimated} />
            </div>
          ))}
        </div>
      </div>
    </motion.div>
  )
}
