import { formatLocationWithFullAddress, formatSessionLength, shootDateLabelOf } from "../api/shootScheduleLabel.ts"
import type { SameDayPlan, ShootSchedule } from "../api/types.ts"
import { clockLabelOfMinuteWithDayNote, shootWindowMinuteRange, type MinuteRange } from "../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { SameDayPlansNotice } from "./plans/SameDayPlansNotice.tsx"
import { Button } from "./Button.tsx"
import { TruncatedText } from "./TruncatedText.tsx"

// Shown in the session once every shoot schedule is stored and before location
// options are searched. Pressing Confirm starts that search. A correction is
// typed in the reply box, so this card has no edit controls. It is only for the
// plan's first confirmation. A later change comes as a proposal card.

type ShootScheduleConfirmationCardProps = {
  shootSchedule: ShootSchedule
  // The full address of the landmark the map matched (`Plan.place_formatted_address`),
  // or null when the schedule names no landmark. The card shows it, because the
  // match can be a different place with the same name: "Paradise trailhead" in
  // Washington matched a parking lot in Maltby, 100 km from Mount Rainier.
  placeFormattedAddress: string | null
  // The person's other confirmed shoots on this day. The card warns about them
  // but still lets the person confirm.
  sameDayPlans: SameDayPlan[]
  isBusy: boolean
  onConfirm: () => void
}

type FactChipProps = {
  iconName: string
  label: string
  value: string | null
  // How many lines the value may wrap to before it is cut. A full address needs two.
  valueMaxLines?: 1 | 2
  className?: string
}

export function FactChip({ iconName, label, value, valueMaxLines = 1, className = "" }: FactChipProps) {
  return (
    <div
      className={`flex items-center gap-4 rounded-shape-md border border-surface-container-high/70 bg-surface-container p-4 ${className}`}
    >
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-shape-sm bg-primary-container/15 text-primary">
        <MaterialIcon size="md" name={iconName} />
      </div>
      <div className="min-w-0">
        <span className="block eyebrow-label">{label}</span>
        <TruncatedText
          text={value ?? "Not set"}
          maxLines={valueMaxLines}
          className="block text-label-lg font-semibold text-on-surface"
        />
      </div>
    </div>
  )
}

type ShootWindowStripProps = {
  // The schedule's window as minutes of the shoot day, from `shootWindowMinuteRange`.
  shootWindow: MinuteRange
}

// The window's length, and its start and end times. A time after midnight
// carries "(next day)", so a Reykjavik sunset shoot that starts at 00:02 on the
// night after the shoot date does not read as the morning of the shoot date.
export function ShootWindowStrip({ shootWindow }: ShootWindowStripProps) {
  const sessionLengthLabel = formatSessionLength(shootWindow)
  return (
    <div className="flex flex-col items-center justify-between gap-4 rounded-shape-md border border-surface-container-high bg-surface-container-lowest p-4 @md:flex-row">
      <div className="flex w-full items-center gap-3 @md:w-auto">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-shape-sm bg-surface-container-high text-primary">
          <MaterialIcon size="md" name="schedule" />
        </div>
        <div>
          <span className="block eyebrow-label">Shoot Window</span>
          <span className="text-label-lg font-medium text-on-surface-variant">
            {sessionLengthLabel}
          </span>
        </div>
      </div>
      <div className="flex w-full items-center justify-center gap-3 rounded-shape-md border border-surface-container-high/80 bg-surface-container px-4 py-2 @md:w-auto">
        <div className="flex flex-col items-center @md:items-start">
          <span className="eyebrow-label">Start Time</span>
          <span className="font-mono text-title-lg leading-tight font-semibold text-primary">
            {clockLabelOfMinuteWithDayNote(shootWindow.startMinutes)}
          </span>
        </div>
        <div className="flex items-center px-2 text-outline-variant">
          <span className="inline-block h-px w-6 bg-outline-variant" />
          <MaterialIcon size="md" name="arrow_forward" className="-mx-1 text-primary" />
          <span className="inline-block h-px w-6 bg-outline-variant" />
        </div>
        <div className="flex flex-col items-center @md:items-end">
          <span className="eyebrow-label">End Time</span>
          <span className="font-mono text-title-lg leading-tight font-semibold text-primary">
            {clockLabelOfMinuteWithDayNote(shootWindow.endMinutes)}
          </span>
        </div>
      </div>
    </div>
  )
}

export function ShootScheduleConfirmationCard({
  shootSchedule,
  placeFormattedAddress,
  sameDayPlans,
  isBusy,
  onConfirm,
}: ShootScheduleConfirmationCardProps) {
  const shootWindow = shootWindowMinuteRange(shootSchedule)
  const shootDateLabel = shootDateLabelOf(shootSchedule)

  return (
    <div className="ml-11 flex flex-col gap-6">
      <h2 className="pt-1 text-title-lg font-medium tracking-tight text-on-surface">Confirm what we have</h2>
      <div className="relative overflow-hidden rounded-shape-lg border border-surface-container-high bg-surface-container-low p-6 shadow-floating backdrop-blur-sm">
        <div className="pointer-events-none absolute -top-20 -right-20 h-48 w-48 rounded-full bg-primary-container/10 blur-3xl" />
        {/* A container, so the strip and chips fit the width they are given, such as the narrow drawer. */}
        <div className="@container space-y-4">
          {shootWindow !== null ? <ShootWindowStrip shootWindow={shootWindow} /> : null}
          <div className="grid grid-cols-1 gap-3 @lg:grid-cols-2">
            <FactChip iconName="photo_camera" label="Subject" value={shootSchedule.subject} />
            <FactChip iconName="calendar_today" label="Date" value={shootDateLabel} />
            {/* The whole matched address, with its town, so a wrong match is visible before
                the person confirms. The name the person typed alone hid it. */}
            <FactChip
              iconName="location_on"
              label="Location"
              value={formatLocationWithFullAddress(shootSchedule, placeFormattedAddress)}
              valueMaxLines={2}
              className="@lg:col-span-2"
            />
          </div>
        </div>
        <SameDayPlansNotice sameDayPlans={sameDayPlans} ownWindow={shootSchedule} className="mt-4" />
        <div className="mt-5 flex items-center justify-between gap-3 border-t border-surface-container-high pt-4">
          <div className="flex-1 text-body-md text-outline">
            <p>Look this over and confirm we have everything correct.</p>
            <p>Need to change something? Let me know in the session.</p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <Button
              type="button"
              disabled={isBusy}
              onClick={onConfirm}
              className="inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-shape-md bg-primary-container px-5 h-control-md text-label-lg font-semibold text-on-primary-container shadow-glow-sm transition-all hover:bg-secondary active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <MaterialIcon size="md" name="check_circle" />
              <span>{isBusy ? "Confirming…" : "Confirm"}</span>
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
