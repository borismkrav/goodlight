import { MaterialIcon } from "./MaterialIcon.tsx"
import { TruncatedText } from "./TruncatedText.tsx"

type ReadoutTileProps = {
  iconName: string
  label: string
  value: string
  detail?: string
}

// One labelled number on the plan screen, such as the sun's height or the wind
// speed. The sun and weather panels both build their readouts from it.
export function ReadoutTile({ iconName, label, value, detail }: ReadoutTileProps) {
  return (
    <div className="flex items-center gap-3 rounded-shape-sm border border-surface-container-high/40 bg-surface-container/50 p-3">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-shape-sm border border-primary/20 bg-primary-container/15 text-primary">
        <MaterialIcon size="md" name={iconName} />
      </div>
      <div className="min-w-0">
        <div className="eyebrow-label">{label}</div>
        <TruncatedText as="div" text={value} className="text-body-md font-semibold text-on-surface" />
        {detail ? <TruncatedText as="div" text={detail} className="text-label-md text-on-surface-variant" /> : null}
      </div>
    </div>
  )
}
