import { useState } from "react"
import { formatLocation, formatShootWindowLabel, shootDateLabelOf } from "../api/shootScheduleLabel.ts"
import { formatTimeAgo } from "../dateFormat.ts"
import type { ShootScheduleLocationEntry } from "../api/types.ts"
import { ErrorMessage } from "./ErrorMessage.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { ScrollArea } from "./ScrollArea.tsx"
import { Button } from "./Button.tsx"

// The plan's history, shown in the drawer's History tab: every schedule the
// user confirmed and the location that went with it, newest first. Nothing
// about a plan is set in stone, so each earlier version can be brought back
// with its own schedule and location.

type ShootScheduleHistoryProps = {
  entries: ShootScheduleLocationEntry[]
  errorMessage: string | null
  isBusy: boolean
  onRestore: (shootScheduleLocationId: string) => void
}

// "Architecture · Tue, Oct 13, 2026 · 16:00 – 18:00 · Lisbon", from what the
// entry's schedule has. Parts the schedule does not have are left out.
function scheduleSummaryOf(entry: ShootScheduleLocationEntry): string {
  const shootSchedule = entry.shoot_schedule
  if (shootSchedule === null) {
    return "No schedule"
  }
  const summaryParts = [
    shootSchedule.subject,
    shootDateLabelOf(shootSchedule),
    formatShootWindowLabel(shootSchedule),
    formatLocation(shootSchedule),
  ].filter((part): part is string => part !== null && part !== "")
  return summaryParts.join(" · ")
}

function locationLineOf(entry: ShootScheduleLocationEntry): string {
  if (entry.shoot_location === null) {
    return "No location chosen yet"
  }
  const approvalLabel = entry.location_approved_at !== null ? "approved" : "not approved"
  return `${entry.shoot_location.location_name} (${approvalLabel})`
}

export function ShootScheduleHistory({ entries, errorMessage, isBusy, onRestore }: ShootScheduleHistoryProps) {
  // Read once when the tab opens, so the "ago" labels stay steady while it is showing.
  const [nowMilliseconds] = useState(() => Date.now())
  return (
    <div className="flex min-h-0 flex-1 flex-col" aria-label="Schedule and location history">
      <ScrollArea className="flex-1 space-y-4 p-4">
        {errorMessage !== null ? <ErrorMessage message={errorMessage} /> : null}
        {entries.length === 0 && errorMessage === null ? (
          <p className="text-body-md text-outline">Confirmed versions of this plan will show up here.</p>
        ) : null}
        {entries.map((entry) => {
          const isCurrent = entry.plan_association === "current"
          const cardClassName = isCurrent
            ? "border-primary/30 bg-surface-container hover:border-primary/50"
            : "border-surface-container-high/60 bg-surface-container-low/70 hover:border-surface-container-highest"
          return (
            <div
              key={entry.shoot_schedule_location_id}
              className={`space-y-3 rounded-shape-md border p-4 shadow-raised transition-all ${cardClassName}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-label-lg font-semibold text-on-surface">{scheduleSummaryOf(entry)}</span>
                  </div>
                  <div className="font-mono text-body-sm text-outline">
                    {formatTimeAgo(new Date(entry.created_at), new Date(nowMilliseconds))}
                  </div>
                </div>
                {isCurrent ? (
                  <span className="flex shrink-0 items-center gap-1 rounded-shape-xs bg-tertiary/15 px-2 py-1 font-mono text-label-md text-tertiary">
                    <MaterialIcon size="xs" name="check" />
                    Active
                  </span>
                ) : (
                  <HoverTooltip label="Restore this version" className="inline-flex shrink-0">
                    <Button
                      type="button"
                      disabled={isBusy}
                      className="flex shrink-0 cursor-pointer items-center gap-1 rounded-shape-sm bg-surface-container-high px-3 py-1 font-mono text-label-md text-on-surface-variant transition-colors hover:bg-surface-bright hover:text-primary disabled:cursor-not-allowed disabled:opacity-50"
                      onClick={() => onRestore(entry.shoot_schedule_location_id)}
                    >
                      <MaterialIcon size="xs" name="history" />
                      <span>Restore</span>
                    </Button>
                  </HoverTooltip>
                )}
              </div>
              <p className="flex items-center gap-2 text-body-md leading-relaxed text-on-surface-variant">
                <MaterialIcon size="sm" name="location_on" className="text-primary" />
                <span>{locationLineOf(entry)}</span>
              </p>
            </div>
          )
        })}
      </ScrollArea>
    </div>
  )
}
