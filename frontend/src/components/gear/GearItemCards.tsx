import type { ReactNode } from "react"
import type { OwnedCamera, OwnedLens, OwnedMountAdapter } from "../../api/types.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { Button } from "../Button.tsx"
import { OptionsMenuButton, type OptionsMenuItem } from "../OptionsMenuButton.tsx"
import {
  apertureLabelOf,
  autofocusLabelOf,
  filterThreadLabelOf,
  focalRangeLabelOf,
  lensKindLabelOf,
  mountAdapterNameOf,
  sensorLabelOf,
  SPEC_CHIP_CLASS_NAME,
} from "./gearLabels.ts"

// The cards of the Gear page: one per camera body, lens, and mount adapter the
// person owns. Every value on a card comes from the inventory the API returned.
// Each card has a "more options" menu with Make Default or Remove Default, and
// Archive or Unarchive. An archived card is greyed out, has no default, and
// cannot be made the default.

// What a lens card says about the camera body the person selected.
// - none: no body is selected, so the card shows the lens's own mount.
// - native: the lens has the body's mount.
// - adapted: the lens fits through the owned adapters named.
// - incompatible: the lens does not fit the body, so the card is dimmed.
export type LensFitForSelectedCamera =
  | { kind: "none" }
  | { kind: "native"; mountName: string }
  | { kind: "adapted"; mountAdapterNames: string[] }
  | { kind: "incompatible"; cameraName: string }

// What every card's menu needs from the page: whether the menu is open,
// whether a change to the item is running, and the two changes it can make.
export type GearItemMenuControls = {
  isMenuOpen: boolean
  isChangePending: boolean
  onToggleMenu: () => void
  onCloseMenu: () => void
  onSetDefault: (isDefault: boolean) => void
  onSetArchived: (isArchived: boolean) => void
}

const CARD_CLASS_NAME =
  "group relative flex flex-col justify-between rounded-shape-md border bg-surface-container-low p-4 transition-all duration-short"

// Make Default or Remove Default, then Archive or Unarchive. An archived item
// only offers Unarchive, because it cannot be the default.
function gearItemMenuItemsOf(
  isDefault: boolean,
  isArchived: boolean,
  menuControls: GearItemMenuControls,
): OptionsMenuItem[] {
  if (isArchived) {
    return [{ label: "Unarchive", iconName: "unarchive", onSelect: () => menuControls.onSetArchived(false) }]
  }
  const defaultMenuItem: OptionsMenuItem = isDefault
    ? { label: "Remove default", iconName: "star_half", onSelect: () => menuControls.onSetDefault(false) }
    : { label: "Make default", iconName: "star", onSelect: () => menuControls.onSetDefault(true) }
  return [defaultMenuItem, { label: "Archive", iconName: "archive", onSelect: () => menuControls.onSetArchived(true) }]
}

function GearItemMenu({
  isDefault,
  isArchived,
  menuControls,
}: {
  isDefault: boolean
  isArchived: boolean
  menuControls: GearItemMenuControls
}) {
  return (
    <span className={menuControls.isChangePending ? "pointer-events-none opacity-50" : ""}>
      <OptionsMenuButton
        isOpen={menuControls.isMenuOpen}
        placement="floating"
        menuItems={gearItemMenuItemsOf(isDefault, isArchived, menuControls)}
        onToggle={menuControls.onToggleMenu}
        onClose={menuControls.onCloseMenu}
      />
    </span>
  )
}

// The small labels next to the maker: Default, Archived, and how many the
// person owns when they own more than one.
function GearItemBadges({
  isDefault,
  isArchived,
  quantity,
}: {
  isDefault: boolean
  isArchived: boolean
  quantity: number
}) {
  return (
    <>
      {isDefault ? (
        <span className="inline-flex items-center gap-1 rounded-shape-xs bg-tertiary/15 px-2 py-1 text-label-md text-tertiary">
          <MaterialIcon size="xs" name="star" />
          Default
        </span>
      ) : null}
      {isArchived ? (
        <span className="inline-flex items-center gap-1 rounded-shape-xs bg-surface-variant/70 px-2 py-1 text-label-md text-outline">
          <MaterialIcon size="xs" name="inventory_2" />
          Archived
        </span>
      ) : null}
      {quantity > 1 ? (
        <span className="inline-flex items-center rounded-shape-xs bg-surface-container-high px-2 py-1 font-mono text-body-sm text-on-surface-variant">
          ×{quantity}
        </span>
      ) : null}
    </>
  )
}

// The header every card shares: the maker, the badges, the name, and the menu.
function GearItemHeader({
  makerName,
  itemName,
  isDefault,
  isArchived,
  quantity,
  menuControls,
  trailing,
}: {
  makerName: string | null
  itemName: string
  isDefault: boolean
  isArchived: boolean
  quantity: number
  menuControls: GearItemMenuControls
  trailing?: ReactNode
}) {
  return (
    <div className="flex items-start justify-between gap-2">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          {makerName !== null ? (
            <span className="font-mono text-label-md text-outline uppercase">{makerName}</span>
          ) : null}
          <GearItemBadges isDefault={isDefault} isArchived={isArchived} quantity={quantity} />
        </div>
        <h3 className="text-body-lg font-semibold break-words text-on-surface transition-colors group-hover:text-primary">
          {itemName}
        </h3>
      </div>
      <div className="flex shrink-0 items-center gap-1">
        {trailing}
        <GearItemMenu isDefault={isDefault} isArchived={isArchived} menuControls={menuControls} />
      </div>
    </div>
  )
}

type CameraCardProps = {
  camera: OwnedCamera
  fittingLensCount: number
  isSelected: boolean
  onSelect: () => void
  menuControls: GearItemMenuControls
}

// A camera body. Pressing it selects it, and the lens cards then say whether
// each lens fits it. An archived body cannot be selected, because it counts as
// not owned and fits no lens. A click anywhere on the card selects it. For the
// keyboard, the camera picture is the toggle button that selects it; the card
// itself is not a button, because it holds the "more options" menu, and a
// control inside another control is not announced by a screen reader.
export function CameraCard({ camera, fittingLensCount, isSelected, onSelect, menuControls }: CameraCardProps) {
  const borderClassName = isSelected
    ? "border-2 border-primary shadow-glow-md"
    : "border-surface-container-high hover:border-outline"
  const archivedClassName = camera.is_archived ? "opacity-60" : "cursor-pointer"

  return (
    <div
      className={`${CARD_CLASS_NAME} ${borderClassName} ${archivedClassName}`}
      onClick={camera.is_archived ? undefined : onSelect}
    >
      <div className="flex items-start gap-3">
        <Button
          type="button"
          aria-label={`Select ${camera.maker} ${camera.model}`}
          aria-pressed={isSelected}
          disabled={camera.is_archived}
          className={`flex h-12 w-12 shrink-0 cursor-pointer items-center justify-center rounded-shape-sm border disabled:cursor-default ${isSelected ? "border-primary/40 bg-surface-container-high text-primary" : "border-surface-container-high bg-surface-container text-outline"}`}
          onClick={(clickEvent) => {
            clickEvent.stopPropagation()
            onSelect()
          }}
        >
          <MaterialIcon size="lg" name="photo_camera" />
        </Button>
        <div className="min-w-0 flex-1">
          <GearItemHeader
            makerName={camera.maker}
            itemName={camera.model}
            isDefault={camera.is_default}
            isArchived={camera.is_archived}
            quantity={camera.quantity}
            menuControls={menuControls}
          />
          <span className={`font-mono text-label-md ${isSelected ? "font-medium text-primary" : "text-outline"}`}>
            {camera.mount_name}
          </span>
        </div>
      </div>
      <div className="mt-4 flex items-center justify-between border-t border-surface-container-high pt-3 text-label-md text-outline">
        <span className="flex items-center gap-2">
          <MaterialIcon size="xs" name="sensors" />
          {sensorLabelOf(camera.crop_factor)}
        </span>
        <span className="flex items-center gap-2 font-mono text-body-sm text-on-surface-variant">
          <MaterialIcon size="xs" name="link" />
          {fittingLensCount === 1 ? "1 lens fits" : `${fittingLensCount} lenses fit`}
        </span>
      </div>
    </div>
  )
}

// The line at the bottom of a lens card: the lens's mount with no body
// selected, or how it fits the selected body.
function LensFitFooter({ lens, lensFit }: { lens: OwnedLens; lensFit: LensFitForSelectedCamera }) {
  if (lensFit.kind === "native") {
    return (
      <span className="flex items-center gap-1 font-medium text-tertiary">
        <MaterialIcon size="sm" name="check_circle" />
        Native {lensFit.mountName}
      </span>
    )
  }
  if (lensFit.kind === "adapted") {
    return (
      <span className="flex items-center gap-1 font-medium text-secondary">
        <MaterialIcon size="sm" name="swap_horiz" />
        Via {lensFit.mountAdapterNames.join(" or ")}
      </span>
    )
  }
  if (lensFit.kind === "incompatible") {
    return (
      <span className="flex items-center gap-1 font-medium text-outline">
        <MaterialIcon size="sm" name="cancel" />
        Doesn't fit {lensFit.cameraName}
      </span>
    )
  }
  return <span className="font-mono text-outline">{lens.mount_name}</span>
}

type LensCardProps = {
  lens: OwnedLens
  lensFit: LensFitForSelectedCamera
  menuControls: GearItemMenuControls
}

export function LensCard({ lens, lensFit, menuControls }: LensCardProps) {
  const isDimmed = lens.is_archived || lensFit.kind === "incompatible"
  const dimmedClassName = isDimmed
    ? "border-surface-container-high/40 opacity-50 hover:opacity-100"
    : "border-surface-container-high hover:border-primary/50"
  const shortestFocalLengthMm = lens.focal_length_min_mm
  const longestFocalLengthMm = lens.focal_length_max_mm
  return (
    <div className={`${CARD_CLASS_NAME} ${dimmedClassName}`}>
      <div className="space-y-3">
        <GearItemHeader
          makerName={lens.maker}
          itemName={lens.model}
          isDefault={lens.is_default}
          isArchived={lens.is_archived}
          quantity={lens.quantity}
          menuControls={menuControls}
          trailing={
            <span className="inline-flex items-center rounded-full border border-primary/30 bg-primary-container/20 px-2 py-1 font-mono text-label-md font-bold text-primary">
              {apertureLabelOf(lens.max_aperture)}
            </span>
          }
        />
        <div className="flex flex-wrap items-center gap-2">
          <span className={SPEC_CHIP_CLASS_NAME}>{lensKindLabelOf(shortestFocalLengthMm, longestFocalLengthMm)}</span>
          <span className={SPEC_CHIP_CLASS_NAME}>{focalRangeLabelOf(shortestFocalLengthMm, longestFocalLengthMm)}</span>
          <span className={SPEC_CHIP_CLASS_NAME}>{filterThreadLabelOf(lens.filter_thread_mm)}</span>
        </div>
      </div>
      <div className="mt-4 flex items-center justify-between border-t border-surface-container-high pt-3 text-label-md">
        <LensFitFooter lens={lens} lensFit={lensFit} />
      </div>
    </div>
  )
}

type MountAdapterCardProps = {
  mountAdapter: OwnedMountAdapter
  menuControls: GearItemMenuControls
}

export function MountAdapterCard({ mountAdapter, menuControls }: MountAdapterCardProps) {
  const autofocusLabel = autofocusLabelOf(mountAdapter.keeps_autofocus)
  const archivedClassName = mountAdapter.is_archived
    ? "border-surface-container-high/40 opacity-50 hover:opacity-100"
    : "border-surface-container-high hover:border-primary/40"
  return (
    <div className={`${CARD_CLASS_NAME} ${archivedClassName}`}>
      <GearItemHeader
        makerName={mountAdapter.maker}
        itemName={mountAdapter.model ?? mountAdapterNameOf(mountAdapter)}
        isDefault={mountAdapter.is_default}
        isArchived={mountAdapter.is_archived}
        quantity={mountAdapter.quantity}
        menuControls={menuControls}
        trailing={
          autofocusLabel === null ? null : (
            <span className="rounded-shape-xs border border-surface-container-high bg-surface-container px-2 py-1 font-mono text-label-md font-medium text-primary">
              {autofocusLabel}
            </span>
          )
        }
      />
      <p className="mt-1 font-mono text-body-md text-outline">
        {mountAdapter.from_mount_name} lens → {mountAdapter.to_mount_name} body
      </p>
    </div>
  )
}
