import type { PlanGear } from "../../../api/planGearTypes.ts"
import type { Shot, ShotList } from "../../../api/shotTypes.ts"
import { buildShotListLayout, formatShotNumber, type SetupGroup } from "../../../shots/shotListLayout.ts"
import {
  captureStatusChipClassNames,
  captureStatusIconNames,
  captureStatusLabels,
  shotTypeIconNames,
  shotTypeLabels,
} from "../shots/shotLabels.ts"
import { PhotoPlaceholder } from "../../PhotoPlaceholder.tsx"
import { PrintChip, PrintEmptyMessage, PrintGroupHeading } from "./PrintSectionParts.tsx"

type PrintedShotCardProps = {
  shot: Shot
  shotNumber: number
  kitNames: string[]
}

// One shot as a compact card that is never split across two pages: its number
// and title, its framing and capture status, the notes on pose and light, the
// kit it needs, and its reference picture. The picture sits in a small 48px
// box and is scaled down whole (`object-contain`) instead of cropped, so a
// portrait or landscape photo keeps its shape and the card stays short. A shot
// with no picture gets the app's camera placeholder in the same box, so every
// card has the same layout and matches the Shot List tab.
function PrintedShotCard({ shot, shotNumber, kitNames }: PrintedShotCardProps) {
  const shotDetails = [
    { label: "Pose", value: shot.pose },
    { label: "Lighting", value: shot.lighting },
    { label: "Kit", value: kitNames.length > 0 ? kitNames.join(", ") : null },
  ].filter((shotDetail) => shotDetail.value !== null && shotDetail.value !== "")

  return (
    <article className="flex gap-2 rounded-shape-md border border-surface-container-high bg-surface-container p-2 break-inside-avoid">
      {shot.reference_image_url === null ? (
        <div className="size-12 shrink-0 overflow-hidden rounded-shape-xs">
          <PhotoPlaceholder iconSize="md" />
        </div>
      ) : (
        <img
          alt=""
          src={shot.reference_image_url}
          className="size-12 shrink-0 rounded-shape-xs object-contain"
        />
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex items-start gap-2">
          <span className="font-mono text-title-md text-primary">{formatShotNumber(shotNumber)}</span>
          <h4 className="flex-1 text-title-sm text-on-surface">{shot.title}</h4>
          {shot.shot_type === null ? null : (
            <PrintChip iconName={shotTypeIconNames[shot.shot_type]} label={shotTypeLabels[shot.shot_type]} />
          )}
          <PrintChip
            iconName={captureStatusIconNames[shot.capture_status]}
            label={captureStatusLabels[shot.capture_status]}
            className={captureStatusChipClassNames[shot.capture_status]}
          />
        </div>
        {shot.description === null || shot.description === "" ? null : (
          <p className="text-body-sm text-on-surface-variant">{shot.description}</p>
        )}
        {shotDetails.length === 0 ? null : (
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0">
            {shotDetails.map((shotDetail) => (
              <div key={shotDetail.label} className="contents">
                <dt className="eyebrow-label">{shotDetail.label}</dt>
                <dd className="text-body-sm text-on-surface">{shotDetail.value}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </article>
  )
}

type PrintedShotGroupProps = {
  heading: string
  shots: Shot[]
  shotNumberById: Map<string, number>
  kitNameById: Map<string, string>
}

function PrintedShotGroup({ heading, shots, shotNumberById, kitNameById }: PrintedShotGroupProps) {
  return (
    <div className="flex flex-col gap-2">
      <h4 className="text-label-lg tracking-wider text-on-surface-variant uppercase break-after-avoid">{heading}</h4>
      {shots.length === 0 ? (
        <p className="text-body-md text-outline">No shots in this setup yet.</p>
      ) : (
        shots.map((shot) => {
          const kitNames: string[] = []
          for (const planGearId of shot.plan_gear_ids) {
            const kitName = kitNameById.get(planGearId)
            if (kitName !== undefined) {
              kitNames.push(kitName)
            }
          }
          return (
            <PrintedShotCard
              key={shot.shot_id}
              shot={shot}
              shotNumber={shotNumberById.get(shot.shot_id) ?? 0}
              kitNames={kitNames}
            />
          )
        })
      )}
    </div>
  )
}

function setupHeadingOf(setupGroup: SetupGroup): string {
  if (setupGroup.setup === null) {
    return "No setup"
  }
  return `Setup ${setupGroup.setupLetter} — ${setupGroup.setup.setup_name}`
}

type ShotListPrintSectionProps = {
  shotList: ShotList
  planGear: PlanGear[]
}

// The Shot List tab on paper. It is grouped and numbered by the same
// `buildShotListLayout` the tab uses, so "Setup B, shot 07" in the PDF is the
// same shot a teammate sees in the app.
export function ShotListPrintSection({ shotList, planGear }: ShotListPrintSectionProps) {
  const shotListLayout = buildShotListLayout(shotList)
  // A shot may plan a kit item that is still a suggestion, but the printed kit
  // list holds only accepted items, so the paper names only those on a shot too.
  const acceptedKitItems = planGear.filter((item) => item.plan_gear_status === "accepted")
  const kitNameById = new Map(acceptedKitItems.map((item) => [item.plan_gear_id, item.display_name]))
  const hasShots = shotListLayout.shotNumberById.size > 0
  if (!hasShots) {
    return <PrintEmptyMessage message="No shots on the list yet." />
  }

  return (
    <div className="flex flex-col gap-6">
      {shotListLayout.locationRuns.map((locationRun) => {
        const locationShotCount = locationRun.setupGroups.reduce(
          (shotCount, setupGroup) => shotCount + setupGroup.shots.length,
          0,
        )
        const locationHeading =
          locationRun.locationNumber === null || locationRun.locationName === null
            ? "No location"
            : `Location ${formatShotNumber(locationRun.locationNumber)} — ${locationRun.locationName}`
        return (
          <div key={locationRun.shotLocationId ?? "no-location"} className="flex flex-col gap-4">
            {shotListLayout.showsLocationHeadings ? (
              <PrintGroupHeading detail={`${locationShotCount} ${locationShotCount === 1 ? "shot" : "shots"}`}>
                {locationHeading}
              </PrintGroupHeading>
            ) : null}
            {locationRun.setupGroups.map((setupGroup) => (
              <PrintedShotGroup
                key={setupGroup.setup?.shot_setup_id ?? "no-setup"}
                heading={setupHeadingOf(setupGroup)}
                shots={setupGroup.shots}
                shotNumberById={shotListLayout.shotNumberById}
                kitNameById={kitNameById}
              />
            ))}
          </div>
        )
      })}
      {shotListLayout.unassignedShots.length === 0 ? null : (
        <PrintedShotGroup
          heading="No setup"
          shots={shotListLayout.unassignedShots}
          shotNumberById={shotListLayout.shotNumberById}
          kitNameById={kitNameById}
        />
      )}
    </div>
  )
}
