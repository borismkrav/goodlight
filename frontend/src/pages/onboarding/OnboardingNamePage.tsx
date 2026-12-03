import { type KeyboardEvent, type ReactNode, useRef } from "react"
import { Navigate, useNavigate } from "react-router-dom"
import { useOnboardingAnswers } from "./onboardingAnswers.ts"
import { OnboardingFooter } from "./OnboardingFooter.tsx"

// Step 1: the visitor types the first and the last name the profile is stored
// under, each in its own box, so no code has to guess where one typed name
// divides. The last name is optional, because some people have one name.
export function OnboardingNamePage() {
  const navigate = useNavigate()
  const { answers, updateAnswers } = useOnboardingAnswers()
  const lastNameInputRef = useRef<HTMLInputElement>(null)
  const hasName = answers.firstName.trim() !== ""

  function continueToPreferredName() {
    if (hasName) {
      navigate("/onboarding/2")
    }
  }

  function moveToLastNameOnEnter(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      lastNameInputRef.current?.focus()
    }
  }

  function continueOnEnter(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      continueToPreferredName()
    }
  }

  return (
    <>
      <main className="relative layer-raised mx-auto -mt-8 flex w-full max-w-reading flex-1 flex-col items-center justify-center px-6">
        <div className="flex w-full flex-col items-center text-center">
          <h1 className="mb-10 max-w-2xl text-headline-lg font-medium tracking-tight text-on-surface window-medium:text-display-md window-expanded:text-display-lg">
            First, what is your name?
          </h1>
          <div className="w-full max-w-xl">
            <div className="grid grid-cols-1 gap-4 text-left window-medium:grid-cols-2">
              <NameBox label="First name">
                <input
                  autoFocus
                  autoComplete="given-name"
                  placeholder="e.g. Maya"
                  value={answers.firstName}
                  onChange={(event) => updateAnswers({ firstName: event.currentTarget.value })}
                  onKeyDown={moveToLastNameOnEnter}
                  maxLength={200}
                  className="w-full bg-transparent py-1 text-title-lg leading-tight font-normal tracking-tight text-on-surface outline-none placeholder:text-outline/60"
                />
              </NameBox>
              <NameBox label="Last name (optional)">
                <input
                  ref={lastNameInputRef}
                  autoComplete="family-name"
                  placeholder="e.g. Lin"
                  value={answers.lastName}
                  onChange={(event) => updateAnswers({ lastName: event.currentTarget.value })}
                  onKeyDown={continueOnEnter}
                  maxLength={200}
                  className="w-full bg-transparent py-1 text-title-lg leading-tight font-normal tracking-tight text-on-surface outline-none placeholder:text-outline/60"
                />
              </NameBox>
            </div>
            <div className="mt-3 flex items-center justify-end px-2 text-body-sm text-on-surface-variant">
              <span className="flex items-center gap-1 rounded-shape-xs border border-surface-container-high bg-surface/70 px-2 py-1 font-mono text-body-sm text-on-surface-variant/80">
                Press <kbd className="font-semibold text-primary-container">Enter ↵</kbd> to continue
              </span>
            </div>
          </div>
        </div>
      </main>
      <OnboardingFooter
        stepNumber={1}
        backLabel="Back to Profiles"
        onBack={() => navigate("/")}
        onContinue={continueToPreferredName}
        isContinueDisabled={!hasName}
      />
    </>
  )
}

// Steps 2 and 3 are meaningless without step 1's name, so a visitor who
// opens them directly goes back to step 1.
export function RedirectToNameStep() {
  return <Navigate to="/onboarding/1" replace />
}

type NameBoxProps = {
  label: string
  children: ReactNode
}

// A labelled box that wraps one name input and lights up while it has focus.
function NameBox({ label, children }: NameBoxProps) {
  return (
    <label className="flex flex-col gap-2">
      <span className="px-2 text-label-md text-on-surface-variant">{label}</span>
      <span className="flex items-center rounded-shape-lg border border-surface-container-high bg-surface/80 px-5 py-3 backdrop-blur-xl transition-all duration-medium focus-within:border-primary-container focus-within:shadow-glow-lg hover:border-primary-container/60">
        {children}
      </span>
    </label>
  )
}
