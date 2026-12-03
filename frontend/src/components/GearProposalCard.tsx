import { useState } from "react"
import type { GearCardDetails, GearCardState, GearProposal, GearType } from "../api/types.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import {
  apertureLabelOf,
  autofocusLabelOf,
  focalRangeLabelOf,
  lensKindLabelOf,
  sensorLabelOf,
  SPEC_CHIP_CLASS_NAME,
} from "./gear/gearLabels.ts"
import { Button } from "./Button.tsx"

// One gear card in a session with no plan. Claude shows one card per camera,
// lens, or adapter the person named. Nothing is added to the person's gear
// until they press the card's button: Save adds the item with the count set by
// the "+" and "-" buttons, and Unarchive brings back an item they archived. A
// card for an item they already have says so and has no button. The card reads
// everything it shows from the stored card, so it redraws after a button press.

// The API refuses a count below 1, because a person cannot own zero of an item.
const MINIMUM_QUANTITY = 1
const MAXIMUM_QUANTITY = 99

const ICON_NAME_BY_GEAR_TYPE: Record<GearType, string> = {
  camera: "photo_camera",
  lens: "lens",
  mount_adapter: "swap_horiz",
}

type GearProposalCardProps = {
  gearProposal: GearProposal
  // True while any request is in flight or the session cannot take changes.
  isActionDisabled: boolean
  // True while the request for this card's button runs.
  isPressing: boolean
  onSave: (gearProposalId: string, quantity: number) => void
  onUnarchive: (gearProposalId: string) => void
}

// The small facts under the card's name. Which facts apply depends on the gear type.
function specLabelsOf(gearType: GearType, gearDetails: GearCardDetails): string[] {
  const specLabels: (string | null)[] = []
  const shortestFocalLengthMm = gearDetails.focal_length_min_mm
  const longestFocalLengthMm = gearDetails.focal_length_max_mm
  if (gearType === "camera") {
    specLabels.push(
      gearDetails.mount_name,
      gearDetails.crop_factor === null ? null : sensorLabelOf(gearDetails.crop_factor),
    )
  }
  if (gearType === "lens") {
    specLabels.push(gearDetails.mount_name)
    if (shortestFocalLengthMm !== null && longestFocalLengthMm !== null) {
      specLabels.push(
        focalRangeLabelOf(shortestFocalLengthMm, longestFocalLengthMm),
        lensKindLabelOf(shortestFocalLengthMm, longestFocalLengthMm),
      )
    }
  }
  if (gearType === "mount_adapter") {
    specLabels.push(
      `${gearDetails.mount_name ?? "?"} → ${gearDetails.to_mount_name ?? "?"}`,
      autofocusLabelOf(gearDetails.keeps_autofocus),
    )
  }
  return specLabels.filter((specLabel): specLabel is string => specLabel !== null)
}

type QuantityStepperProps = {
  quantity: number
  isDisabled: boolean
  onChange: (quantity: number) => void
}

function QuantityStepper({ quantity, isDisabled, onChange }: QuantityStepperProps) {
  const stepButtonClassName =
    "inline-flex size-control-sm cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-40"
  return (
    <div className="inline-flex items-center rounded-shape-sm border border-surface-container-high bg-surface-container-low">
      <Button
        type="button"
        aria-label="One fewer"
        disabled={isDisabled || quantity <= MINIMUM_QUANTITY}
        onClick={() => onChange(quantity - 1)}
        className={stepButtonClassName}
      >
        <MaterialIcon size="md" name="remove" />
      </Button>
      <span className="min-w-8 text-center font-mono text-label-lg text-on-surface" aria-live="polite">
        {quantity}
      </span>
      <Button
        type="button"
        aria-label="One more"
        disabled={isDisabled || quantity >= MAXIMUM_QUANTITY}
        onClick={() => onChange(quantity + 1)}
        className={stepButtonClassName}
      >
        <MaterialIcon size="md" name="add" />
      </Button>
    </div>
  )
}

type GearCardStatusBadgeProps = {
  iconName: string
  text: string
  isHighlighted: boolean
}

function GearCardStatusBadge({ iconName, text, isHighlighted }: GearCardStatusBadgeProps) {
  const colorClassName = isHighlighted
    ? "bg-primary-container/15 text-primary"
    : "bg-surface-container-high text-on-surface-variant"
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-shape-xs px-2 py-1 text-label-md font-semibold tracking-wider uppercase ${colorClassName}`}
    >
      <MaterialIcon size="xs" name={iconName} />
      {text}
    </span>
  )
}

// The bottom of a card that has no button: what happened to it.
function resolvedStatusOf(cardState: GearCardState, quantity: number): GearCardStatusBadgeProps | null {
  if (cardState === "saved") {
    return { iconName: "check_circle", text: `Saved ×${quantity}`, isHighlighted: true }
  }
  if (cardState === "unarchived") {
    return { iconName: "unarchive", text: "Back in your gear", isHighlighted: true }
  }
  if (cardState === "already_owned") {
    return { iconName: "inventory_2", text: `Already in your gear ×${quantity}`, isHighlighted: false }
  }
  return null
}

const ACTION_BUTTON_CLASS_NAME =
  "inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-shape-md bg-primary-container px-4 h-control-md text-label-lg font-semibold text-on-primary-container shadow-glow-sm transition-all hover:bg-secondary active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"

export function GearProposalCard({
  gearProposal,
  isActionDisabled,
  isPressing,
  onSave,
  onUnarchive,
}: GearProposalCardProps) {
  const [selectedQuantity, setSelectedQuantity] = useState(gearProposal.quantity)
  const gearDetails = gearProposal.gear_details
  const cardTitle = gearDetails.model ?? gearDetails.display_name
  const specLabels = specLabelsOf(gearProposal.gear_type, gearDetails)
  const resolvedStatus = resolvedStatusOf(gearProposal.card_state, gearProposal.quantity)

  return (
    <div className="flex flex-col gap-3 rounded-shape-md border border-surface-container-high bg-surface-container-low p-4">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-shape-sm border border-surface-container-high bg-surface-container text-primary">
          <MaterialIcon size="lg" name={ICON_NAME_BY_GEAR_TYPE[gearProposal.gear_type]} />
        </div>
        <div className="flex min-w-0 flex-1 flex-col">
          {gearDetails.maker !== null ? (
            <span className="font-mono text-label-md text-outline uppercase">{gearDetails.maker}</span>
          ) : null}
          <span className="text-body-lg font-semibold text-on-surface">{cardTitle}</span>
        </div>
        {gearDetails.max_aperture !== null ? (
          <span className="inline-flex shrink-0 items-center rounded-full border border-primary/30 bg-primary-container/20 px-2 py-1 font-mono text-label-md font-bold text-primary">
            {apertureLabelOf(gearDetails.max_aperture)}
          </span>
        ) : null}
      </div>
      {specLabels.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2">
          {specLabels.map((specLabel) => (
            <span key={specLabel} className={SPEC_CHIP_CLASS_NAME}>
              {specLabel}
            </span>
          ))}
        </div>
      ) : null}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-surface-container-high pt-3">
        {gearProposal.card_state === "save_offered" ? (
          <>
            <QuantityStepper
              quantity={selectedQuantity}
              isDisabled={isActionDisabled}
              onChange={setSelectedQuantity}
            />
            <Button
              type="button"
              disabled={isActionDisabled}
              onClick={() => onSave(gearProposal.gear_proposal_id, selectedQuantity)}
              className={ACTION_BUTTON_CLASS_NAME}
            >
              <MaterialIcon size="md" name="add_circle" />
              <span>{isPressing ? "Saving…" : "Save"}</span>
            </Button>
          </>
        ) : null}
        {gearProposal.card_state === "unarchive_offered" ? (
          <>
            <span className="text-body-md text-outline">You archived this earlier.</span>
            <Button
              type="button"
              disabled={isActionDisabled}
              onClick={() => onUnarchive(gearProposal.gear_proposal_id)}
              className={ACTION_BUTTON_CLASS_NAME}
            >
              <MaterialIcon size="md" name="unarchive" />
              <span>{isPressing ? "Unarchiving…" : "Unarchive"}</span>
            </Button>
          </>
        ) : null}
        {resolvedStatus !== null ? <GearCardStatusBadge {...resolvedStatus} /> : null}
      </div>
    </div>
  )
}
