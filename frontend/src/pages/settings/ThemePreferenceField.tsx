import { updatePersonThemePreference } from "../../api/personClient.ts"
import type { ThemePreference } from "../../api/types.ts"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { SegmentedToggle, type SegmentedToggleChoice } from "../../components/SegmentedToggle.tsx"
import { useImmediatePersonSettingSave } from "../../hooks/useImmediatePersonSettingSave.ts"

// The three themes, in the order the toggle shows them. The values match the
// check on `planner.person.theme_preference`.
const themePreferenceChoices: SegmentedToggleChoice<ThemePreference>[] = [
  { value: "system", label: "System", iconName: "contrast" },
  { value: "light", label: "Light", iconName: "light_mode" },
  { value: "dark", label: "Dark", iconName: "dark_mode" },
]

// The Theme row on the Appearance settings page: the label with a
// System / Light / Dark toggle on the line below it. A click saves the theme at once
// with `PUT /api/people/{person_id}/theme-preference` through
// `useImmediatePersonSettingSave`, without the page's two-second wait, so the
// person sees the new theme right away. The toggle is disabled while
// the request runs, so a second click cannot race the first.
export function ThemePreferenceField() {
  const person = useSelectedPerson()
  const themePreferenceSave = useImmediatePersonSettingSave<ThemePreference>({
    savedValue: person.theme_preference,
    saveSetting: (themePreference) =>
      updatePersonThemePreference(person.person_id, { theme_preference: themePreference }),
    successMessage: "Theme saved",
    failureMessage: "Your theme could not be saved.",
  })

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col items-start gap-2">
        <span className="text-body-lg text-on-surface">Theme</span>
        <SegmentedToggle
          ariaLabel="Theme"
          choices={themePreferenceChoices}
          selectedValue={themePreferenceSave.shownValue}
          onSelect={themePreferenceSave.saveValue}
          isDisabled={themePreferenceSave.isSaving}
        />
      </div>
      {themePreferenceSave.errorMessage === null ? null : (
        <ErrorMessage message={themePreferenceSave.errorMessage} />
      )}
    </div>
  )
}
