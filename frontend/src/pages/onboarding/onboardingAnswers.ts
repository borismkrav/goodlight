import { createContext, useContext } from "react"
import type { PersonGenre, PersonLevel } from "../../api/types.ts"

// What the three onboarding steps have collected so far. The browser keeps
// it in memory, and in session storage so a reload keeps it, and sends it in one
// request after the last step, so leaving halfway stores nothing on the server.
export type OnboardingAnswers = {
  firstName: string
  // Empty for a person with one name.
  lastName: string
  preferredName: string
  usesRealName: boolean
  level: PersonLevel | null
  genres: PersonGenre[]
}

export const emptyOnboardingAnswers: OnboardingAnswers = {
  firstName: "",
  lastName: "",
  preferredName: "",
  usesRealName: false,
  level: null,
  genres: [],
}

const STORAGE_KEY = "onboarding-answers"

// The answers typed so far, read back after a reload, or the empty answers when
// there are none or the stored text is not readable. They live in session
// storage, not local storage: a reload on step 2 must not send the visitor back
// to an empty step 1, but a name typed in a tab that was closed is not kept.
export function readStoredOnboardingAnswers(): OnboardingAnswers {
  try {
    const storedText = window.sessionStorage.getItem(STORAGE_KEY)
    if (storedText === null) {
      return emptyOnboardingAnswers
    }
    return { ...emptyOnboardingAnswers, ...(JSON.parse(storedText) as Partial<OnboardingAnswers>) }
  } catch {
    return emptyOnboardingAnswers
  }
}

// Keeps the answers for a reload of this tab. A browser that refuses storage
// only loses the reload safety, so the error is not shown.
export function storeOnboardingAnswers(answers: OnboardingAnswers): void {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(answers))
  } catch {
    // Storage is unavailable, so a reload starts onboarding again.
  }
}

// Forgets the answers once the person exists, so a later onboarding starts empty.
export function clearStoredOnboardingAnswers(): void {
  try {
    window.sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // Nothing was stored, or storage is unavailable.
  }
}

type OnboardingContextValue = {
  answers: OnboardingAnswers
  updateAnswers: (changedAnswers: Partial<OnboardingAnswers>) => void
}

export const OnboardingContext = createContext<OnboardingContextValue | null>(null)

export function useOnboardingAnswers(): OnboardingContextValue {
  const contextValue = useContext(OnboardingContext)
  if (contextValue === null) {
    throw new Error("useOnboardingAnswers must be used inside OnboardingLayout")
  }
  return contextValue
}
