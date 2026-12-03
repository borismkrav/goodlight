import { clockTextOfMinute, formatDurationMinutes } from "../../../schedule/scheduleMinutes.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { entryKindIconNames } from "./dayLabels.ts"

type ShotHoverCardProps = {
  shotName: string
  // The shot's reference picture, or null when the shot has none.
  thumbnailUrl: string | null
  startMinuteOfShootDay: number
  endMinuteOfShootDay: number
}

type ShotTimeFactProps = {
  label: string
  value: string
}

function ShotTimeFact({ label, value }: ShotTimeFactProps) {
  return (
    <div className="flex flex-col">
      <dt className="text-label-md text-on-surface-variant">{label}</dt>
      <dd className="text-body-md font-medium text-on-surface">{value}</dd>
    </div>
  )
}

// The content of the hover bubble of a shot block on the Shoot Day chart: the
// shot's picture, its name, and its start, end and total length. A block can be
// too narrow to show any of this, so the card gives a quick look at a shot
// without opening it. It is shown through `useHoverTooltip`, which places it
// beside the block. The picture keeps its own proportions: a tall or wide image
// is scaled down until it fits the card's width and a maximum height, and is
// never cropped. A shot with no picture gets a tile with the shot icon.
export function ShotHoverCard({
  shotName,
  thumbnailUrl,
  startMinuteOfShootDay,
  endMinuteOfShootDay,
}: ShotHoverCardProps) {
  return (
    <div className="flex w-56 flex-col gap-2">
      {thumbnailUrl === null ? (
        <div className="flex aspect-video w-full items-center justify-center rounded-shape-xs bg-surface-container-highest text-on-surface-variant">
          <MaterialIcon size="xl" name={entryKindIconNames.shot} />
        </div>
      ) : (
        <img
          src={thumbnailUrl}
          alt=""
          className="mx-auto max-h-48 max-w-full rounded-shape-xs object-contain"
        />
      )}
      <p className="text-body-md font-semibold text-on-surface">{shotName}</p>
      <dl className="grid grid-cols-3 gap-2">
        <ShotTimeFact label="Start" value={clockTextOfMinute(startMinuteOfShootDay)} />
        <ShotTimeFact label="End" value={clockTextOfMinute(endMinuteOfShootDay)} />
        <ShotTimeFact
          label="Total"
          value={formatDurationMinutes(endMinuteOfShootDay - startMinuteOfShootDay)}
        />
      </dl>
    </div>
  )
}
