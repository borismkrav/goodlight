import { ConfirmDialog } from "./ConfirmDialog.tsx"

const replaceConfirmButtonClassName =
  "flex cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 h-control-md text-body-md font-medium text-on-primary-container transition-colors hover:bg-primary-fixed-dim"

// The "Replace location?" confirmation. The plan already has an approved
// location, and approving this card from any session replaces it. The earlier
// location stays in the plan's history.
export function ReplaceLocationDialog({
  currentLocationName,
  newLocationName,
  onCancel,
  onConfirm,
}: {
  currentLocationName: string
  newLocationName: string
  onCancel: () => void
  onConfirm: () => void
}) {
  return (
    <ConfirmDialog
      iconName="swap_horiz"
      iconWellClassName="bg-primary-container/15 text-primary"
      heading="Replace location?"
      body={
        <>
          <span className="block">
            This plan's location is{" "}
            <strong className="font-semibold text-on-surface">{currentLocationName}</strong>. Approving{" "}
            <strong className="font-semibold text-on-surface">{newLocationName}</strong> replaces it.
          </span>
          <span className="mt-4 block">The earlier location stays in the plan's history, so you can restore it.</span>
        </>
      }
      confirmLabel="Replace Location"
      confirmIconName="check"
      confirmClassName={replaceConfirmButtonClassName}
      shouldConfirmOnCommandEnter
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  )
}
