import { useState } from "react"
import { errorText } from "../../api/apiClient.ts"
import { updatePersonThemeColors } from "../../api/personClient.ts"
import { Button } from "../../components/Button.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import {
  useReplaceSelectedPerson,
  useSelectedPerson,
} from "../../contexts/selectedPersonContext.ts"
import { useShowSnackbar } from "../../contexts/snackbarContext.ts"
import { useAppliedThemeColors } from "../../hooks/useAppliedThemeColors.ts"
import { useDelayedAutoSave } from "../../hooks/useDelayedAutoSave.ts"
import {
  BUILT_IN_THEME_SWATCH_COLORS,
  hasChosenThemeColor,
  NO_CUSTOM_THEME_COLORS,
  readThemeColorsOfPerson,
  THEME_COLOR_ROLES,
  type ThemeColorRole,
  type ThemeColors,
} from "../../theme/themeColors.ts"

// The name shown under each swatch and read by screen readers.
const THEME_COLOR_LABELS: Record<ThemeColorRole, string> = {
  primary: "Primary",
  secondary: "Secondary",
  tertiary: "Tertiary",
  neutral: "Neutral",
}

// What each color is used for, shown under its name. The built-in primary and
// secondary are both amber, so the names alone do not tell the two swatches apart.
const THEME_COLOR_USES: Record<ThemeColorRole, string> = {
  primary: "Buttons, links",
  secondary: "Hover, accents",
  tertiary: "Success, status",
  neutral: "Backgrounds",
}

// The Colors row on the Appearance settings page, under Font: four round
// swatches (primary, secondary, tertiary, and a neutral that tints the
// backgrounds) and a Reset to default button.
//
// A pick shows at once. The field keeps the colors being edited in
// `draftThemeColors` and hands them to `useAppliedThemeColors`, which rewrites
// the page's color variables, so every screen element repaints while the
// person is still dragging in the browser's color picker. Saving waits for the
// person to stop: `useDelayedAutoSave` sends
// `PUT /api/people/{person_id}/theme-colors` two seconds after the last
// change, and sends at once if the person leaves the page first. Dragging
// through a hundred shades therefore sends one request, not a hundred.
//
// Reset to default saves at once and does not wait. Its button is colored
// with the `recovery` tokens, which a person's colors never change, so it
// stays readable even after a palette that made the rest of the page hard
// to read. It is disabled while no color is chosen, because there is nothing
// to reset.
export function ThemeColorsField() {
  const person = useSelectedPerson()
  const replaceSelectedPerson = useReplaceSelectedPerson()
  const showSnackbar = useShowSnackbar()
  const savedThemeColors = readThemeColorsOfPerson(person)
  const [draftThemeColors, setDraftThemeColors] = useState<ThemeColors>(savedThemeColors)
  const [isResetting, setIsResetting] = useState(false)

  useAppliedThemeColors(draftThemeColors)

  async function saveThemeColors(themeColors: ThemeColors) {
    const updatedPerson = await updatePersonThemeColors(person.person_id, {
      theme_primary_color: themeColors.primary,
      theme_secondary_color: themeColors.secondary,
      theme_tertiary_color: themeColors.tertiary,
      theme_neutral_color: themeColors.neutral,
    })
    replaceSelectedPerson(updatedPerson)
  }

  useDelayedAutoSave({
    draft: draftThemeColors,
    savedDraft: savedThemeColors,
    isDraftValid: true,
    saveDraft: saveThemeColors,
    failureMessage: "Your colors could not be saved.",
  })

  function chooseColor({ themeColorRole, color }: { themeColorRole: ThemeColorRole; color: string }) {
    setDraftThemeColors((currentThemeColors) => ({ ...currentThemeColors, [themeColorRole]: color }))
  }

  async function resetToDefaultColors() {
    setDraftThemeColors(NO_CUSTOM_THEME_COLORS)
    setIsResetting(true)
    try {
      await saveThemeColors(NO_CUSTOM_THEME_COLORS)
      showSnackbar({ tone: "success", message: "Colors reset to default" })
    } catch (error: unknown) {
      showSnackbar({ tone: "error", message: errorText(error, "Your colors could not be reset.") })
    } finally {
      setIsResetting(false)
    }
  }

  return (
    <div className="flex flex-col items-start gap-2">
      <span id="theme-colors-label" className="text-body-lg text-on-surface">
        Colors
      </span>
      <div role="group" aria-labelledby="theme-colors-label" className="flex flex-wrap items-center gap-4">
        {THEME_COLOR_ROLES.map((themeColorRole) => (
          <label
            key={themeColorRole}
            className="flex cursor-pointer flex-col items-center gap-1 text-label-md text-on-surface-variant"
          >
            <input
              type="color"
              value={draftThemeColors[themeColorRole] ?? BUILT_IN_THEME_SWATCH_COLORS[themeColorRole]}
              onChange={(event) => chooseColor({ themeColorRole, color: event.target.value })}
              className="theme-color-swatch size-control-md rounded-full ring-1 ring-outline-variant"
            />
            <span className="text-on-surface">{THEME_COLOR_LABELS[themeColorRole]}</span>
            <span className="text-body-sm text-outline">{THEME_COLOR_USES[themeColorRole]}</span>
          </label>
        ))}
        <Button
          type="button"
          onClick={() => void resetToDefaultColors()}
          disabled={isResetting || !hasChosenThemeColor(draftThemeColors)}
          className="flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm bg-recovery px-4 text-label-lg text-on-recovery transition-opacity duration-short enabled:hover:opacity-85 disabled:cursor-default disabled:opacity-40"
        >
          <MaterialIcon name="restart_alt" size="sm" />
          Reset to default
        </Button>
      </div>
    </div>
  )
}
