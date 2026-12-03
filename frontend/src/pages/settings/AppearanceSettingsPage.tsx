import { FontPreferenceField } from "./FontPreferenceField.tsx"
import { SettingsPageFrame } from "./SettingsPageFrame.tsx"
import { ThemeColorsField } from "./ThemeColorsField.tsx"
import { ThemeColorsPreview } from "./ThemeColorsPreview.tsx"
import { ThemePreferenceField } from "./ThemePreferenceField.tsx"
import { UnitsField } from "./UnitsField.tsx"

// `/settings/appearance`: the person picks the color theme, the font the app's
// text uses, the units for temperature and distance, and their own accent
// colors, in that order. Colors come last, with the preview under them, so the
// preview sits next to the controls that change it. There is no Save button.
// `ThemePreferenceField`, `FontPreferenceField` and `UnitsField` each save as
// soon as a choice is clicked, and
// `ThemeColorsField` shows a color at once and saves it shortly after the
// person stops changing it, so the change takes effect at once.
export function AppearanceSettingsPage() {
  return (
    <SettingsPageFrame
      title="Appearance"
      description="Customize appearance to your liking."
    >
      <ThemePreferenceField />
      <FontPreferenceField />
      <UnitsField />
      <ThemeColorsField />
      <ThemeColorsPreview />
    </SettingsPageFrame>
  )
}
