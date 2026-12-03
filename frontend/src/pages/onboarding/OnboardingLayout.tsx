import { useState } from "react"
import { Link, Outlet, useNavigate } from "react-router-dom"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { ConstellationCanvas } from "./ConstellationCanvas.tsx"
import {
  OnboardingContext,
  readStoredOnboardingAnswers,
  storeOnboardingAnswers,
  type OnboardingAnswers,
} from "./onboardingAnswers.ts"
import { HoverTooltip } from "../../components/HoverTooltip.tsx"
import { Button } from "../../components/Button.tsx"
import { useAppliedFontPreference } from "../../hooks/useAppliedFontPreference.ts"
import { useAppliedThemeColors } from "../../hooks/useAppliedThemeColors.ts"
import { useAppliedThemePreference } from "../../hooks/useAppliedThemePreference.ts"
import { NO_CUSTOM_THEME_COLORS } from "../../theme/themeColors.ts"

// The frame around the three onboarding steps. It owns the answers, so a step
// the visitor goes back to, or a reload of the page, still shows what they typed, and it draws the
// background and the header once, so the steps only render their own content.
// Onboarding has no person yet, so it always uses the dark theme, the app's
// built-in colors and the app's default font, Nunito.
export function OnboardingLayout() {
  useAppliedThemePreference("dark")
  useAppliedFontPreference("nunito")
  useAppliedThemeColors(NO_CUSTOM_THEME_COLORS)
  const navigate = useNavigate()
  const [answers, setAnswers] = useState<OnboardingAnswers>(readStoredOnboardingAnswers)

  function updateAnswers(changedAnswers: Partial<OnboardingAnswers>) {
    const nextAnswers = { ...answers, ...changedAnswers }
    storeOnboardingAnswers(nextAnswers)
    setAnswers(nextAnswers)
  }

  return (
    <OnboardingContext.Provider value={{ answers, updateAnswers }}>
      <div className="relative flex min-h-svh w-full flex-col justify-between bg-surface font-sans text-on-surface antialiased selection:bg-primary-container/30 selection:text-primary-fixed">
        <ConstellationCanvas />
        <header className="relative layer-sticky flex w-full shrink-0 items-center justify-between px-8 py-6 select-none">
          <Link to="/" className="group flex items-center gap-3 transition-opacity hover:opacity-85">
            <span className="relative flex h-8 w-8 items-center justify-center overflow-hidden rounded-shape-sm border border-surface-container-high bg-surface-container-low p-1 shadow-raised transition-colors group-hover:border-primary-container/50">
              <img alt="" className="h-full w-full object-contain" src="/app-icon-transparent.svg" />
            </span>
            <span className="flex items-baseline gap-2">
              <span className="text-title-sm font-semibold tracking-tight text-on-surface">GoodLight</span>
              <span className="font-mono text-body-sm text-outline">/ onboarding</span>
            </span>
          </Link>
          <HoverTooltip label="Exit onboarding">
            <Button
              type="button"
              aria-label="Exit onboarding"
              onClick={() => navigate("/")}
              className="flex size-control-sm cursor-pointer items-center justify-center rounded-full border border-surface-container-high bg-surface/80 text-on-surface-variant transition-colors hover:border-primary-container/60 hover:text-on-surface"
            >
              <MaterialIcon size="sm" name="close" />
            </Button>
          </HoverTooltip>
        </header>
        <Outlet />
      </div>
    </OnboardingContext.Provider>
  )
}
