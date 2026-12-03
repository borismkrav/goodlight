import { Link } from "react-router-dom"
import type { Person } from "../../api/types.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ScrollArea } from "../ScrollArea.tsx"
import { PersonAvatar } from "./PersonAvatar.tsx"
import { fullNameOf, profileSummaryOf } from "./profileLabels.ts"
import { Button } from "../Button.tsx"

type ProfilePickerCardProps = {
  people: Person[]
  onSelectPerson: (person: Person) => void
}

// The home page card shown when `planner.person` has rows. Choosing a row
// calls `onSelectPerson`, and "New Profile" opens the first onboarding step.
// Only the list of people scrolls. The heading and "New Profile" sit outside
// it, so a person with many profiles still sees how to make another one.
export function ProfilePickerCard({ people, onSelectPerson }: ProfilePickerCardProps) {
  return (
    <div data-collision-surface className="pointer-events-auto mx-4 mt-28 flex max-h-profile-picker w-full max-w-md flex-col rounded-shape-md border border-surface-container-high bg-surface/90 p-5 shadow-floating backdrop-blur-xl">
      <div className="mb-4 flex items-center gap-2">
        <span className="h-1.5 w-1.5 rounded-full bg-primary-container" />
        <span className="font-mono text-label-md tracking-wider text-on-surface-variant uppercase">Select Profile</span>
      </div>
      <ScrollArea className="min-h-0 flex-1">
        <ul className="flex flex-col gap-2">
          {people.map((person) => {
            const profileSummary = profileSummaryOf(person)
            return (
              <li key={person.person_id}>
                <Button
                  type="button"
                  onClick={() => onSelectPerson(person)}
                  className="group flex w-full cursor-pointer items-center justify-between rounded-shape-sm border border-surface-container-high bg-surface-container-lowest/90 p-3 text-left transition-all hover:border-primary-container/60 hover:bg-surface-container"
                >
                  <span className="flex items-center gap-3">
                    <PersonAvatar person={person} size="medium" className="group-hover:border-primary-container/50" />
                    <span>
                      <span className="block text-title-md text-on-surface transition-colors group-hover:text-primary-container">
                        {fullNameOf(person)}
                      </span>
                      {profileSummary === "" ? null : (
                        <span className="block text-body-lg text-on-surface-variant">{profileSummary}</span>
                      )}
                    </span>
                  </span>
                  <MaterialIcon
                    size="sm"
                    name="arrow_forward"
                    className="text-outline transition-colors group-hover:text-primary-container"
                  />
                </Button>
              </li>
            )
          })}
        </ul>
      </ScrollArea>
      <div className="mt-3 pt-3">
        <Link
          to="/onboarding/1"
          className="flex w-fit items-center gap-2 text-body-sm text-on-surface-variant transition-colors hover:text-primary-container"
        >
          <MaterialIcon size="sm" name="person_add" />
          <span>New Profile</span>
        </Link>
      </div>
    </div>
  )
}
