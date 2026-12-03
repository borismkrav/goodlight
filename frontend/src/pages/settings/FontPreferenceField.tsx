import { updatePersonFontPreference } from "../../api/personClient.ts"
import type { FontPreference } from "../../api/types.ts"
import { DropdownSelect, type DropdownSelectChoice } from "../../components/DropdownSelect.tsx"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useImmediatePersonSettingSave } from "../../hooks/useImmediatePersonSettingSave.ts"

// The fonts, in the order the dropdown lists them: the plain sans-serif fonts
// first, then the ones with a clearly different look that stay easy to read
// (rounded, grotesque and monospace sans-serifs, then serifs, then
// handwriting), then the operating system's own font. The values match the
// check on `planner.person.font_preference`. Each `labelClassName` is a font
// token in `index.css` that draws the font's name in its own font, written
// out in full so Tailwind finds it.
const fontPreferenceChoices: DropdownSelectChoice<FontPreference>[] = [
  { value: "geist", label: "Geist", labelClassName: "font-geist" },
  { value: "inter", label: "Inter", labelClassName: "font-inter" },
  { value: "ibm_plex_sans", label: "IBM Plex Sans", labelClassName: "font-ibm-plex-sans" },
  { value: "atkinson_hyperlegible", label: "Atkinson Hyperlegible", labelClassName: "font-atkinson-hyperlegible" },
  { value: "space_grotesk", label: "Space Grotesk", labelClassName: "font-space-grotesk" },
  { value: "lexend", label: "Lexend", labelClassName: "font-lexend" },
  { value: "nunito", label: "Nunito", labelClassName: "font-nunito" },
  { value: "quicksand", label: "Quicksand", labelClassName: "font-quicksand" },
  { value: "josefin_sans", label: "Josefin Sans", labelClassName: "font-josefin-sans" },
  { value: "bricolage_grotesque", label: "Bricolage Grotesque", labelClassName: "font-bricolage-grotesque" },
  { value: "dm_mono", label: "DM Mono", labelClassName: "font-dm-mono" },
  { value: "geist_mono", label: "Geist Mono", labelClassName: "font-geist-mono" },
  { value: "playfair_display", label: "Playfair Display", labelClassName: "font-playfair-display" },
  { value: "fraunces", label: "Fraunces", labelClassName: "font-fraunces" },
  { value: "lora", label: "Lora", labelClassName: "font-lora" },
  { value: "roboto_slab", label: "Roboto Slab", labelClassName: "font-roboto-slab" },
  { value: "shantell_sans", label: "Shantell Sans", labelClassName: "font-shantell-sans" },
  { value: "playpen_sans", label: "Playpen Sans", labelClassName: "font-playpen-sans" },
  { value: "caveat", label: "Caveat", labelClassName: "font-caveat" },
  { value: "system", label: "System", labelClassName: "font-system" },
]

// The Font row on the Appearance settings page, under Theme: the label with a
// `DropdownSelect` on the line below it, the same shape as the Theme row. The
// button and every row of the list show the font's name in that font, so the
// person can compare them before picking. Picking a row saves the font at once
// with `PUT /api/people/{person_id}/font-preference`,
// without the page's two-second wait, through `useImmediatePersonSettingSave`, and
// `RequirePerson` redraws every page in it. The dropdown is disabled while a
// save runs so a second pick cannot race the first.
export function FontPreferenceField() {
  const person = useSelectedPerson()
  const fontPreferenceSave = useImmediatePersonSettingSave<FontPreference>({
    savedValue: person.font_preference,
    saveSetting: (fontPreference) =>
      updatePersonFontPreference(person.person_id, { font_preference: fontPreference }),
    successMessage: "Font saved",
    failureMessage: "Your font could not be saved.",
  })

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col items-start gap-2">
        <span id="font-preference-label" className="text-body-lg text-on-surface">
          Font
        </span>
        <DropdownSelect
          labelId="font-preference-label"
          choices={fontPreferenceChoices}
          selectedValue={fontPreferenceSave.shownValue}
          onSelect={fontPreferenceSave.saveValue}
          isDisabled={fontPreferenceSave.isSaving}
          widthClassName="w-56"
        />
      </div>
      {fontPreferenceSave.errorMessage === null ? null : (
        <ErrorMessage message={fontPreferenceSave.errorMessage} />
      )}
    </div>
  )
}
