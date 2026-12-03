import { MotionConfig } from "motion/react"
import { Suspense, lazy } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { AppLayout } from "./components/AppLayout.tsx"
import { AppSkeletonTheme } from "./components/AppSkeletonTheme.tsx"
import { PageTransitionLayout } from "./components/PageTransition.tsx"
import { RequirePerson } from "./components/RequirePerson.tsx"
import { RouteErrorBoundary } from "./components/ScreenErrorBoundary.tsx"
import { RouteLoadingScreen } from "./components/RouteLoadingScreen.tsx"
import { SnackbarProvider } from "./components/Snackbar.tsx"
import { LayoutGridOverlay } from "./components/LayoutGridOverlay.tsx"
import { useSubmitFormOnCommandEnter } from "./hooks/useSubmitFormOnCommandEnter.ts"
import { ContactsPage } from "./pages/ContactsPage.tsx"
import { GearPage } from "./pages/GearPage.tsx"
import { OnboardingLayout } from "./pages/onboarding/OnboardingLayout.tsx"
import { OnboardingNamePage } from "./pages/onboarding/OnboardingNamePage.tsx"
import { OnboardingPreferredNamePage } from "./pages/onboarding/OnboardingPreferredNamePage.tsx"
import { OnboardingSkillPage } from "./pages/onboarding/OnboardingSkillPage.tsx"
import { PlanOverview } from "./components/plans/PlanOverview.tsx"
import { planSectionPages } from "./components/plans/planSectionPages.tsx"
import { isPlanTabSection, planSections } from "./components/plans/planSections.ts"
import { PlanPage, PlanSectionRedirect } from "./pages/PlanPage.tsx"
import { PlanPrintPage } from "./pages/PlanPrintPage.tsx"
import { PlansPage } from "./pages/PlansPage.tsx"
import { AgentSettingsPage } from "./pages/settings/AgentSettingsPage.tsx"
import { AppearanceSettingsPage } from "./pages/settings/AppearanceSettingsPage.tsx"
import { PersonalSettingsPage } from "./pages/settings/PersonalSettingsPage.tsx"
import { SettingsLayout } from "./pages/settings/SettingsLayout.tsx"

// The landing page carries the animated canvas code, so it loads only when
// someone opens `/` and the app pages stay lighter.
const LandingPage = lazy(() =>
  import("./pages/LandingPage.tsx").then((module) => ({ default: module.LandingPage })),
)

// `MotionConfig` with `reducedMotion="user"` makes every `motion` animation in the
// app skip movement (position and size) when the person has asked their
// operating system for reduced motion, so a component does not have to check
// that setting itself. Fades still play.
export default function App() {
  // Gives every form in the app the Command+Enter (Ctrl+Enter) shortcut that
  // presses its Save button.
  useSubmitFormOnCommandEnter()
  return (
    <MotionConfig reducedMotion="user">
    <AppSkeletonTheme>
      <SnackbarProvider>
      <BrowserRouter>
        <RouteErrorBoundary placement="whole_window" message="Something went wrong and this screen could not be shown.">
        <Suspense fallback={<RouteLoadingScreen />}>
        <Routes>
          <Route element={<PageTransitionLayout />}>
            <Route path="/" element={<LandingPage />} />
            <Route path="/onboarding" element={<OnboardingLayout />}>
              <Route index element={<Navigate to="1" replace />} />
              <Route path="1" element={<OnboardingNamePage />} />
              <Route path="2" element={<OnboardingPreferredNamePage />} />
              <Route path="3" element={<OnboardingSkillPage />} />
            </Route>
            <Route element={<RequirePerson />}>
              <Route element={<AppLayout />}>
                <Route path="/plans" element={<PlansPage />} />
                <Route path="/plans/:planId" element={<PlanPage />}>
                  <Route index element={<PlanOverview />} />
                  {planSections
                    .filter(isPlanTabSection)
                    .map((section) => (
                      <Route
                        key={section.key}
                        path={section.pathSegment}
                        element={planSectionPages[section.key]}
                      />
                    ))}
                  <Route path="*" element={<PlanSectionRedirect />} />
                </Route>
                <Route path="/contacts" element={<ContactsPage />} />
                <Route path="/gear" element={<GearPage />} />
              </Route>
              <Route path="/settings" element={<SettingsLayout />}>
                <Route index element={<Navigate to="personal" replace />} />
                <Route path="personal" element={<PersonalSettingsPage />} />
                <Route path="appearance" element={<AppearanceSettingsPage />} />
                <Route path="agent" element={<AgentSettingsPage />} />
              </Route>
            </Route>
          </Route>
          <Route path="/print/plans/:planId" element={<PlanPrintPage />} />
        </Routes>
        </Suspense>
        </RouteErrorBoundary>
      </BrowserRouter>
      {import.meta.env.DEV ? <LayoutGridOverlay /> : null}
      </SnackbarProvider>
    </AppSkeletonTheme>
    </MotionConfig>
  )
}
