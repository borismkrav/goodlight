import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { errorText } from "../../api/apiClient.ts"
import { createPerson } from "../../api/personClient.ts"
import type { PersonGenre, PersonLevel } from "../../api/types.ts"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { personGenreLabels, personLevelLabels } from "../../components/profiles/profileLabels.ts"
import { personGenreOptions, personLevelOptions } from "../../components/profiles/profileOptions.ts"
import { storeSelectedPersonId } from "../../selectedPerson.ts"
import { clearStoredOnboardingAnswers, useOnboardingAnswers, type OnboardingAnswers } from "./onboardingAnswers.ts"
import { OnboardingFooter } from "./OnboardingFooter.tsx"
import { RedirectToNameStep } from "./OnboardingNamePage.tsx"
import { Button } from "../../components/Button.tsx"

// Turns the answers into the request body. A skipped preferred name, and
// "Use my real name", are sent as null so the API uses the first name.
function preferredNameToSend(answers: OnboardingAnswers): string | null {
  const trimmedPreferredName = answers.preferredName.trim()
  if (answers.usesRealName || trimmedPreferredName === "") {
    return null
  }
  return trimmedPreferredName
}

// Step 3: skill level (one choice) and shooting genres (any number). It is
// the last step, so Continue and "Skip this step" both create the person.
// Skip sends no level and no genres.
export function OnboardingSkillPage() {
  const navigate = useNavigate()
  const { answers, updateAnswers } = useOnboardingAnswers()
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  if (answers.firstName.trim() === "") {
    return <RedirectToNameStep />
  }

  function toggleGenre(genre: PersonGenre) {
    const nextGenres = answers.genres.includes(genre)
      ? answers.genres.filter((chosenGenre) => chosenGenre !== genre)
      : [...answers.genres, genre]
    updateAnswers({ genres: nextGenres })
  }

  async function createProfile(level: PersonLevel | null, genres: PersonGenre[]) {
    setIsSubmitting(true)
    setErrorMessage(null)
    try {
      const createdPerson = await createPerson({
        first_name: answers.firstName.trim(),
        last_name: answers.lastName.trim(),
        preferred_name: preferredNameToSend(answers),
        level,
        genres,
      })
      storeSelectedPersonId(createdPerson.person_id)
      clearStoredOnboardingAnswers()
      navigate("/plans")
    } catch (error: unknown) {
      setErrorMessage(errorText(error, "The profile could not be created."))
      setIsSubmitting(false)
    }
  }

  return (
    <>
      <main className="@container/page relative layer-raised mx-auto flex w-full max-w-page-narrow flex-1 flex-col items-center justify-center px-8 py-8 pb-8 window-expanded:py-12">
        <div className="my-auto flex w-full flex-col items-center justify-center text-center">
          <h1 className="mb-12 max-w-reading text-headline-lg font-medium tracking-tight text-on-surface window-medium:text-display-sm window-expanded:mb-16 window-expanded:text-display-md">
            What can you tell me about yourself?
          </h1>
          <div className="flex w-full max-w-4xl flex-col gap-14 text-left window-expanded:gap-16">
            <section className="flex flex-col gap-6">
              <div className="flex items-center gap-3 px-1 pb-1">
                <span className="font-mono text-title-sm font-semibold tracking-wider text-on-surface uppercase window-expanded:text-title-md">
                  Photographer Skill Level
                </span>
                <span className="rounded-full border border-surface-container-high bg-surface-container-low px-3 py-1 font-mono text-label-md font-normal text-on-surface-variant">
                  (Choose 1)
                </span>
              </div>
              <div className="layout-grid *:col-span-4 page-expanded:*:col-span-3">
                {personLevelOptions.map((skillOption) => {
                  const isSelected = answers.level === skillOption.level
                  return (
                    <Button
                      key={skillOption.level}
                      type="button"
                      aria-pressed={isSelected}
                      onClick={() => updateAnswers({ level: skillOption.level })}
                      className={`group flex cursor-pointer items-center justify-start rounded-shape-md border bg-surface-container-low/90 p-5 text-left backdrop-blur-md transition-all select-none ${
                        isSelected
                          ? "border-primary-container shadow-glow-md"
                          : "border-surface-container-high hover:border-primary-container/60"
                      }`}
                    >
                      <span className="flex items-center gap-4">
                        <span
                          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-shape-sm border transition-colors ${
                            isSelected
                              ? "border-primary-container/40 bg-primary-container/15 text-primary-container"
                              : "border-surface-container-highest bg-surface-container-high/70 text-on-surface-variant group-hover:text-primary-container"
                          }`}
                        >
                          <MaterialIcon size="lg" name={skillOption.iconName} />
                        </span>
                        <span>
                          <span
                            className={`block text-title-md font-semibold tracking-tight ${
                              isSelected ? "text-primary" : "text-on-surface"
                            }`}
                          >
                            {personLevelLabels[skillOption.level]}
                          </span>
                          <span className="mt-1 block text-body-sm leading-relaxed text-on-surface-variant">
                            {skillOption.description}
                          </span>
                        </span>
                      </span>
                    </Button>
                  )
                })}
              </div>
            </section>
            <section className="flex flex-col gap-6">
              <div className="flex items-center gap-3 px-1 pb-1">
                <span className="font-mono text-title-sm font-semibold tracking-wider text-on-surface uppercase window-expanded:text-title-md">
                  Shooting Genres
                </span>
                <span className="rounded-full border border-surface-container-high bg-surface-container-low px-3 py-1 font-mono text-label-md font-normal text-on-surface-variant">
                  (Select all that apply)
                </span>
              </div>
              <div className="flex flex-wrap justify-center gap-4">
                {personGenreOptions.map((genreOption) => {
                  const isSelected = answers.genres.includes(genreOption.genre)
                  return (
                    <Button
                      key={genreOption.genre}
                      type="button"
                      aria-pressed={isSelected}
                      onClick={() => toggleGenre(genreOption.genre)}
                      className={`flex cursor-pointer items-center gap-3 rounded-full border bg-surface-container-low/90 px-5 h-control-md text-label-lg shadow-raised backdrop-blur-md transition-all select-none ${
                        isSelected
                          ? "border-primary-container text-primary"
                          : "border-surface-container-high text-on-surface-variant hover:border-primary-container/60 hover:text-on-surface"
                      }`}
                    >
                      <MaterialIcon
                        size="md"
                        name={genreOption.iconName}
                        className={isSelected ? "text-primary-container" : "text-on-surface-variant"}
                      />
                      <span>{personGenreLabels[genreOption.genre]}</span>
                      {isSelected ? <MaterialIcon size="sm" name="check" className="text-primary-container" /> : null}
                    </Button>
                  )
                })}
              </div>
            </section>
            {errorMessage === null ? null : <ErrorMessage message={errorMessage} />}
          </div>
        </div>
      </main>
      <OnboardingFooter
        stepNumber={3}
        backLabel="Back to Step 2"
        onBack={() => navigate("/onboarding/2")}
        onContinue={() => void createProfile(answers.level, answers.genres)}
        isContinueDisabled={isSubmitting}
        onSkip={isSubmitting ? undefined : () => void createProfile(null, [])}
      />
    </>
  )
}
