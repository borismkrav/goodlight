import type { Plan } from "../../api/types.ts"
import { useShots } from "../../hooks/useShots.ts"
import { useTimeline } from "../../hooks/useTimeline.ts"
import { buildEntryNamer, buildShotSetupIdByShotId } from "../../schedule/entryNames.ts"
import { buildRowKeyOfBlock } from "../../schedule/scheduleRows.ts"
import { buildShootPlanLocationRows } from "../../schedule/shootPlanLocationRows.ts"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { OverviewSectionLink } from "./OverviewSectionLink.tsx"
import { planSectionOfKey, planSectionPathFor } from "./planSections.ts"

type ShootPlanSectionProps = {
  plan: Plan
  className: string
}

// The Overview's Shoot plan: one row for each row of the Timeline tab (a
// location, "No location", or "Production") that holds a block, with the time the
// row's first block starts, the location's name, and the names of its blocks, and
// a "View timeline" link to the tab. The rows come from the same timeline the tab
// draws (`useTimeline`) and the same shot list (`useShots`), so a block moved or
// accepted on the tab, or a setup moved to another location, shows here without
// a reload.
export function ShootPlanSection({ plan, className }: ShootPlanSectionProps) {
  const { timeline, loadErrorMessage } = useTimeline(plan.plan_id)
  const { shotList, loadErrorMessage: shotListLoadErrorMessage } = useShots(plan.plan_id)
  const timelineSection = planSectionOfKey("day")

  const shots = shotList === null ? [] : shotList.shots
  const setups = shotList === null ? [] : shotList.setups
  const locations = shotList === null ? [] : shotList.locations
  // The rows are built only once both lists have loaded. Until the shot list
  // arrives, every setup and shot would be placed in "No location" and then jump
  // to its real location.
  const locationRows =
    timeline === null || shotList === null
      ? []
      : buildShootPlanLocationRows({
          locations,
          entries: timeline.entries,
          nameOfEntry: buildEntryNamer(shots, setups),
          shotSetupIdByShotId: buildShotSetupIdByShotId(shots),
          rowKeyOfBlock: buildRowKeyOfBlock({ locations, setups, shots }),
        })
  const hasLoadError = loadErrorMessage !== null || shotListLoadErrorMessage !== null
  const isLoadingRows = (timeline === null || shotList === null) && !hasLoadError

  return (
    <section aria-label="Shoot plan" className={`${className} flex flex-col gap-2`}>
      <div className="flex items-center justify-between gap-4">
        <h2 className="text-title-lg font-semibold text-on-surface">Shoot plan</h2>
        <OverviewSectionLink to={planSectionPathFor({ planId: plan.plan_id, section: timelineSection })} label="View timeline" />
      </div>
      {loadErrorMessage !== null ? <ErrorMessage message={loadErrorMessage} /> : null}
      {shotListLoadErrorMessage !== null ? <ErrorMessage message={shotListLoadErrorMessage} /> : null}
      {isLoadingRows ? <p className="text-body-md text-outline">Loading the schedule…</p> : null}
      {timeline !== null && shotList !== null && locationRows.length === 0 ? (
        <p className="text-body-md text-on-surface-variant">No blocks are on the timeline yet.</p>
      ) : null}
      {locationRows.length > 0 ? (
        <ul className="flex flex-col">
          {locationRows.map((locationRow) => (
            <li
              key={locationRow.rowKey}
              className="flex items-start gap-6 border-t border-surface-container-high py-4"
            >
              <span className="w-16 shrink-0 text-title-lg text-on-surface-variant">{locationRow.startClockText}</span>
              <div className="flex min-w-0 flex-col gap-1">
                <TruncatedText as="div" text={locationRow.rowName} className="text-title-md font-semibold text-on-surface" />
                {locationRow.blockNames.length > 0 ? (
                  <TruncatedText
                    as="div"
                    text={locationRow.blockNames.join(" · ")}
                    maxLines={2}
                    className="text-body-md text-on-surface-variant"
                  />
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  )
}
