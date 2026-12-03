import {
  formatLocationWithFullAddress,
  formatNameWithAddress,
  formatSessionLength,
  shootDateLabelOf,
} from "../../../api/shootScheduleLabel.ts"
import type { Plan } from "../../../api/types.ts"
import { formatInstantDate } from "../../../dateFormat.ts"
import type { PlanPrintContent } from "../../../hooks/usePlanPrintContent.ts"
import { formatShootWindowRange, shootWindowMinuteRange } from "../../../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { heroPhotoUrlFor } from "../../PlanHero.tsx"
import { ReadOnlyRichText } from "../notes/ReadOnlyRichText.tsx"
import { NotesPrintSection } from "./NotesPrintSection.tsx"

type CoverFact = {
  iconName: string
  label: string
  value: string
  detail: string | null
}

// The approved place with its address, or the place the schedule names before
// one is approved, the same order the Overview tab reads them in.
function locationLabelOf(plan: Plan): string | null {
  if (plan.shoot_location !== null) {
    const { location_name: locationName, formatted_address: formattedAddress } = plan.shoot_location
    return formattedAddress === null ? locationName : formatNameWithAddress(locationName, formattedAddress)
  }
  if (plan.shoot_schedule === null) {
    return null
  }
  return formatLocationWithFullAddress(plan.shoot_schedule, plan.place_formatted_address)
}

// The facts a reader needs before anything else: when, where, and for how
// long. A fact the plan does not have yet is left out instead of printed blank.
function coverFactsOf(plan: Plan): CoverFact[] {
  const coverFacts: CoverFact[] = []
  const shootSchedule = plan.shoot_schedule
  const shootDateLabel = shootSchedule === null ? null : shootDateLabelOf(shootSchedule)
  if (shootDateLabel !== null) {
    coverFacts.push({ iconName: "event", label: "Date", value: shootDateLabel, detail: null })
  }
  // The window as "17:00 – 19:30", with "(next day)" on an end or a start that is
  // after midnight. Left out while the plan has no start and end.
  const shootWindow = shootSchedule === null ? null : shootWindowMinuteRange(shootSchedule)
  if (shootWindow !== null) {
    coverFacts.push({
      iconName: "schedule",
      label: "Shoot window",
      value: formatShootWindowRange(shootWindow),
      detail: formatSessionLength(shootWindow),
    })
  }
  const locationLabel = locationLabelOf(plan)
  if (locationLabel !== null) {
    coverFacts.push({ iconName: "location_on", label: "Location", value: locationLabel, detail: null })
  }
  return coverFacts
}

function exportDateLabel(): string {
  return formatInstantDate(new Date(), "date")
}

// The first page of the PDF: the plan's photo and name, the shoot facts on one
// row, the plan's description, and, when the Notes tab was chosen, every note.
// A plan with no description prints no description block. The shoot's subject is
// not printed. It is a named page (`plan-print-cover` in `index.css`), so it
// prints without the page footer. The photo has a fixed height, so the facts
// and notes get most of the page. Notes too long for one page carry the cover
// onto the next page.
export function PlanPrintCover({ planPrintContent }: { planPrintContent: PlanPrintContent }) {
  const { plan, person, planNotes } = planPrintContent
  const heroPhotoUrl = heroPhotoUrlFor(plan)
  const coverFacts = coverFactsOf(plan)
  // `planNotes` is null when the Notes tab was not chosen. A plan with no
  // notes prints no Notes heading either.
  const coverNotes = planNotes ?? []

  return (
    <section className="plan-print-cover flex flex-col gap-6">
      <div className="relative h-print-cover-photo shrink-0 overflow-hidden rounded-shape-xl bg-surface-container">
        {heroPhotoUrl === null ? (
          <div className="absolute inset-0 bg-gradient-to-br from-primary-container/40 via-surface-container to-surface-container-lowest" />
        ) : (
          <img alt="" src={heroPhotoUrl} className="absolute inset-0 h-full w-full object-cover" />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-scrim/80 via-scrim/20 to-transparent" />
        <div className="absolute inset-x-0 bottom-0 flex flex-col gap-2 p-8">
          <span className="text-label-lg tracking-widest text-primary-container uppercase">Shoot plan</span>
          <h1 className="text-display-md text-on-photo">{plan.plan_name}</h1>
        </div>
      </div>

      {coverFacts.length === 0 ? null : (
        <dl className="flex gap-3">
          {coverFacts.map((coverFact) => (
            <div
              key={coverFact.label}
              className={`flex gap-3 rounded-shape-md bg-surface-container p-4 ${coverFact.label === "Location" ? "min-w-0 flex-1" : "shrink-0"}`}
            >
              <MaterialIcon size="md" name={coverFact.iconName} className="text-primary" />
              <div className="flex min-w-0 flex-col gap-1">
                <dt className="eyebrow-label">{coverFact.label}</dt>
                <dd className="text-title-sm text-on-surface">{coverFact.value}</dd>
                {coverFact.detail === null ? null : (
                  <dd className="text-body-sm text-on-surface-variant">{coverFact.detail}</dd>
                )}
              </div>
            </div>
          ))}
        </dl>
      )}

      {plan.description_json === null ? null : (
        <ReadOnlyRichText editorState={plan.description_json} ariaLabel="Plan description" />
      )}

      {coverNotes.length === 0 ? null : (
        <div className="flex flex-col gap-3">
          <span className="text-label-md tracking-widest text-outline uppercase">Notes</span>
          <NotesPrintSection planNotes={coverNotes} />
        </div>
      )}

      <p className="mt-auto text-body-sm text-outline">
        Prepared by {person.preferred_name} · {exportDateLabel()}
      </p>
    </section>
  )
}
