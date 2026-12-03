import { useState } from "react"
import { updatePerson } from "../../api/personClient.ts"
import type { CitySuggestion, Person, PersonGenre, PersonLevel, UpdatePersonRequest } from "../../api/types.ts"
import { formatInstantClock, formatInstantDate } from "../../dateFormat.ts"
import { Button } from "../../components/Button.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { personGenreLabels, personLevelLabels } from "../../components/profiles/profileLabels.ts"
import { personGenreOptions, personLevelOptions } from "../../components/profiles/profileOptions.ts"
import { useReplaceSelectedPerson, useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useDelayedAutoSave } from "../../hooks/useDelayedAutoSave.ts"
import { ContactChannelsField } from "./ContactChannelsField.tsx"
import { HomeCitySearchField } from "./HomeCitySearchField.tsx"
import { ProfilePhotoField } from "./ProfilePhotoField.tsx"
import { SettingsPageFrame } from "./SettingsPageFrame.tsx"
import { SettingsChoiceCard } from "./SettingsChoiceCard.tsx"
import { SettingsSection } from "./SettingsSection.tsx"
import { textInputBoxClassName, TEXT_INPUT_CLASS_NAME } from "./settingsTextInputClassNames.ts"

// What the form holds while the person edits. It starts as a copy of the
// selected person, and `useDelayedAutoSave` sends it two seconds after the
// last change.
type PersonalSettingsForm = {
  firstName: string
  lastName: string
  preferredName: string
  homeCity: CitySuggestion | null
  level: PersonLevel | null
  genres: PersonGenre[]
}

// Puts genres in the order the chips are shown. Onboarding stores them in the
// order they were clicked, so without this, turning a chip off and on again
// would count as a change and send a save.
function genresInDisplayOrder(genres: PersonGenre[]): PersonGenre[] {
  const displayedGenres = personGenreOptions.map((genreOption) => genreOption.genre)
  return displayedGenres.filter((genre) => genres.includes(genre))
}

// The stored home city, or null when the person has none. The table stores
// a missing state as null, and the city search sends it as "".
function homeCityOf(person: Person): CitySuggestion | null {
  if (person.locality === null || person.country === null) {
    return null
  }
  return {
    locality: person.locality,
    administrative_area_level_1: person.administrative_area_level_1 ?? "",
    country: person.country,
  }
}

function formFromPerson(person: Person): PersonalSettingsForm {
  return {
    firstName: person.first_name,
    lastName: person.last_name,
    preferredName: person.preferred_name,
    homeCity: homeCityOf(person),
    level: person.level,
    genres: genresInDisplayOrder(person.genres),
  }
}

// A blank preferred name is sent as null, and the API then uses the first
// name, the same as when onboarding skips that step. The page compares this
// request, not the raw form, with the saved person, so typing a trailing
// space does not send a save.
function requestFromForm(form: PersonalSettingsForm): UpdatePersonRequest {
  const trimmedPreferredName = form.preferredName.trim()
  return {
    first_name: form.firstName.trim(),
    last_name: form.lastName.trim(),
    preferred_name: trimmedPreferredName === "" ? null : trimmedPreferredName,
    level: form.level,
    genres: form.genres,
    home_city: form.homeCity,
  }
}

// "today at 11:42" for a save made today, and "Oct 3, 2026 at 11:42"
// for an older one, in the browser's own timezone.
function lastUpdatedLabelOf(updatedAtIso: string): string {
  const updatedAt = new Date(updatedAtIso)
  const timeLabel = formatInstantClock(updatedAt)
  const isToday = updatedAt.toDateString() === new Date().toDateString()
  if (isToday) {
    return `today at ${timeLabel}`
  }
  const dateLabel = formatInstantDate(updatedAt, "date")
  return `${dateLabel} at ${timeLabel}`
}

// `/settings/personal`: the person edits their name, preferred name, home
// city, skill level, and genres, and there is no Save button.
// `useDelayedAutoSave` sends all five with `PUT /api/people/{person_id}` two
// seconds after the last change and shows "Changes saved" in the snackbar.
// A blank first name is not sent, because the API requires one. The last name
// may be blank, for a person with one name. The saved person replaces the one
// in `SelectedPersonContext`, so the sidebar shows the new name and summary
// without loading the person again. The form is not reset from the response,
// so letters typed while a save runs are kept and sent by the next save. The photo is uploaded on its own by
// `ProfilePhotoField` as soon as a file is picked, and
// `ContactChannelsField` saves each contact as soon as it is added, edited,
// or deleted; those take effect at once, so they do not wait. The theme and
// font live on the Appearance page (`AppearanceSettingsPage`) for the same
// reason.
export function PersonalSettingsPage() {
  const person = useSelectedPerson()
  const replaceSelectedPerson = useReplaceSelectedPerson()
  const [form, setForm] = useState<PersonalSettingsForm>(() => formFromPerson(person))
  const isFirstNameMissing = form.firstName.trim() === ""

  useDelayedAutoSave<UpdatePersonRequest>({
    draft: requestFromForm(form),
    savedDraft: requestFromForm(formFromPerson(person)),
    isDraftValid: !isFirstNameMissing,
    saveDraft: async (updatePersonRequest) => {
      replaceSelectedPerson(await updatePerson(person.person_id, updatePersonRequest))
    },
    failureMessage: "Your profile could not be saved.",
  })

  function updateForm(changedFields: Partial<PersonalSettingsForm>) {
    setForm({ ...form, ...changedFields })
  }

  function toggleGenre(genre: PersonGenre) {
    const isChosen = form.genres.includes(genre)
    if (isChosen) {
      updateForm({ genres: form.genres.filter((chosenGenre) => chosenGenre !== genre) })
      return
    }
    updateForm({ genres: genresInDisplayOrder([...form.genres, genre]) })
  }

  return (
    <SettingsPageFrame
      title="My Profile"
      description="Manage your name, home city, contact details, your experience level, and the genres you photograph."
    >
      <SettingsSection
        iconName="badge"
        title="Profile"
        description="Your name, photo, and home city."
        hasWideSpacing
      >
        <ProfilePhotoField />
        <div className="grid grid-cols-1 gap-5 page-medium:grid-cols-2">
          <div className="flex flex-col gap-2">
            <label
              htmlFor="settings-first-name"
              className="flex items-center justify-between text-label-md text-on-surface-variant"
            >
              <span>First Name</span>
              <span className={`text-label-md ${isFirstNameMissing ? "text-error" : "text-outline"}`}>Required</span>
            </label>
            <div className={textInputBoxClassName()}>
              <input
                id="settings-first-name"
                type="text"
                autoComplete="given-name"
                placeholder="Your first name"
                value={form.firstName}
                onChange={(event) => updateForm({ firstName: event.target.value })}
                className={TEXT_INPUT_CLASS_NAME}
              />
            </div>
          </div>
          <div className="flex flex-col gap-2">
            <label
              htmlFor="settings-last-name"
              className="flex items-center justify-between text-label-md text-on-surface-variant"
            >
              <span>Last Name</span>
              <span className="text-label-md text-outline">Optional</span>
            </label>
            <div className={textInputBoxClassName()}>
              <input
                id="settings-last-name"
                type="text"
                autoComplete="family-name"
                placeholder="Your last name"
                value={form.lastName}
                onChange={(event) => updateForm({ lastName: event.target.value })}
                className={TEXT_INPUT_CLASS_NAME}
              />
            </div>
          </div>
          <div className="flex flex-col gap-2">
            <label htmlFor="settings-preferred-name" className="text-label-md text-on-surface-variant">
              Preferred Name
            </label>
            <div className={textInputBoxClassName()}>
              <input
                id="settings-preferred-name"
                type="text"
                placeholder="e.g. Ace, Mac, Lou"
                value={form.preferredName}
                onChange={(event) => updateForm({ preferredName: event.target.value })}
                className={TEXT_INPUT_CLASS_NAME}
              />
            </div>
            <span className="text-label-md text-outline">Leave it blank to use your first name.</span>
          </div>
          <div className="flex flex-col gap-2">
            <label htmlFor="settings-home-city" className="text-label-md text-on-surface-variant">
              Home City
            </label>
            <HomeCitySearchField
              inputId="settings-home-city"
              selectedCity={form.homeCity}
              onSelectedCityChange={(homeCity) => updateForm({ homeCity })}
            />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        iconName="contact_mail"
        title="Contact Info"
        description="How people can reach you. Each change saves right away."
      >
        <ContactChannelsField />
      </SettingsSection>

      <SettingsSection
        iconName="shutter_speed"
        title="Experience Level"
        description="How you describe your photography experience."
      >
        <div role="radiogroup" aria-label="Experience level" className="grid grid-cols-1 gap-4 page-medium:grid-cols-2 page-expanded:grid-cols-4">
          {personLevelOptions.map((levelOption) => (
            <SettingsChoiceCard
              key={levelOption.level}
              iconName={levelOption.iconName}
              label={personLevelLabels[levelOption.level]}
              description={levelOption.description}
              isSelected={form.level === levelOption.level}
              onSelect={() => updateForm({ level: levelOption.level })}
            />
          ))}
        </div>
      </SettingsSection>

      <SettingsSection
        iconName="photo_library"
        title="Genres"
        description="Select your preferred genres."
        aside={
          <span className="flex items-center gap-2 self-start page-medium:self-auto">
            <span className="text-label-md font-medium text-primary">{form.genres.length} Selected</span>
            <span className="text-label-md text-outline">/ {personGenreOptions.length}</span>
          </span>
        }
      >
        <div className="flex flex-wrap gap-3">
          {personGenreOptions.map((genreOption) => {
            const isSelected = form.genres.includes(genreOption.genre)
            return (
              <Button
                key={genreOption.genre}
                type="button"
                aria-pressed={isSelected}
                onClick={() => toggleGenre(genreOption.genre)}
                className={`flex cursor-pointer items-center gap-2 rounded-full px-4 h-control-md text-label-lg transition-all ${
                  isSelected
                    ? "bg-primary-container text-on-primary-container shadow-raised"
                    : "bg-surface-container text-on-surface-variant hover:bg-surface-container-high"
                }`}
              >
                <MaterialIcon
                  size="sm"
                  name={genreOption.iconName}
                  className={isSelected ? "" : "text-outline"}
                />
                <span>{personGenreLabels[genreOption.genre]}</span>
                <MaterialIcon
                  size="sm"
                  name="check"
                  className={isSelected ? "opacity-80" : "opacity-0"}
                />
              </Button>
            )
          })}
        </div>
      </SettingsSection>

      <div className="mb-10 flex items-center gap-2 py-4 text-body-md text-on-surface-variant">
        <MaterialIcon size="sm" name="history" className="text-outline" />
        <span>
          Last updated <strong className="font-medium text-on-surface">{lastUpdatedLabelOf(person.updated_at)}</strong>
        </span>
      </div>
    </SettingsPageFrame>
  )
}
