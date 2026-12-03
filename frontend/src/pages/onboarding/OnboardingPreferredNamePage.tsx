import { type KeyboardEvent } from "react"
import { useNavigate } from "react-router-dom"
import { useOnboardingAnswers } from "./onboardingAnswers.ts"
import { OnboardingFooter } from "./OnboardingFooter.tsx"
import { RedirectToNameStep } from "./OnboardingNamePage.tsx"

// Step 2: the name the app uses when it talks to the person. It is optional.
// "Use my real name" and "Skip this step" both leave it empty, and the API
// then uses the first name.
export function OnboardingPreferredNamePage() {
  const navigate = useNavigate()
  const { answers, updateAnswers } = useOnboardingAnswers()

  if (answers.firstName.trim() === "") {
    return <RedirectToNameStep />
  }

  function continueToSkillStep() {
    navigate("/onboarding/3")
  }

  function skipPreferredName() {
    updateAnswers({ preferredName: "", usesRealName: false })
    navigate("/onboarding/3")
  }

  function continueOnEnter(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      continueToSkillStep()
    }
  }

  return (
    <>
      <main className="relative layer-raised mx-auto -mt-6 flex w-full max-w-reading flex-1 flex-col items-center justify-center px-6">
        <div className="flex w-full flex-col items-center text-center">
          <h1 className="mb-4 max-w-2xl text-headline-lg font-medium tracking-tight text-on-surface window-medium:text-display-md window-expanded:text-display-lg">
            What should we call you?
          </h1>
          <p className="mb-8 max-w-lg text-body-md leading-relaxed text-on-surface-variant window-medium:text-body-lg">
            This is the name we use when we talk to you. It does not have to be your legal name.
          </p>
          <div className="w-full max-w-xl">
            <div className="flex items-center gap-4 rounded-shape-lg border border-surface-container-high bg-surface-container-low/90 px-5 py-4 backdrop-blur-xl transition-all duration-medium focus-within:border-primary-container focus-within:shadow-glow-lg hover:border-primary-container/60">
              <input
                autoFocus
                autoComplete="off"
                aria-label="Preferred name"
                placeholder={'e.g. Ace, "Mac", Lou...'}
                value={answers.usesRealName ? "" : answers.preferredName}
                disabled={answers.usesRealName}
                onChange={(event) => updateAnswers({ preferredName: event.currentTarget.value })}
                onKeyDown={continueOnEnter}
                maxLength={200}
                className="w-full bg-transparent text-title-lg leading-tight font-normal tracking-tight text-on-surface outline-none placeholder:text-outline/60 disabled:cursor-not-allowed disabled:opacity-50 window-medium:text-headline-sm window-expanded:text-headline-md"
              />
            </div>
            <div className="mt-3 flex items-center justify-between px-2 text-body-sm">
              <label className="group/checkbox flex cursor-pointer items-center gap-2 select-none">
                <input
                  type="checkbox"
                  checked={answers.usesRealName}
                  onChange={(event) =>
                    updateAnswers({ usesRealName: event.currentTarget.checked, preferredName: "" })
                  }
                  className="h-4 w-4 cursor-pointer accent-primary-container"
                />
                <span className="text-body-sm text-on-surface-variant transition-colors group-hover/checkbox:text-on-surface">
                  Use my real name
                </span>
              </label>
              <span className="flex items-center gap-1 rounded-shape-xs border border-surface-container-high bg-surface-container-low/80 px-2 py-1 font-mono text-body-sm text-on-surface-variant/80">
                Press <kbd className="font-semibold text-primary-container">Enter ↵</kbd> to continue
              </span>
            </div>
          </div>
        </div>
      </main>
      <OnboardingFooter
        stepNumber={2}
        backLabel="Back to Step 1"
        onBack={() => navigate("/onboarding/1")}
        onContinue={continueToSkillStep}
        isContinueDisabled={false}
        onSkip={skipPreferredName}
      />
    </>
  )
}
