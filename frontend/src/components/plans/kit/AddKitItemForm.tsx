import { useId, useState, type FormEvent } from "react"
import { listOwnedGearChoices } from "../../../api/planGearClient.ts"
import type { NewPlanGear, PlanGearSource, PlanGearType } from "../../../api/planGearTypes.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { useLoadedPlanContent } from "../../../planContentChanges.ts"
import { Button } from "../../Button.tsx"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { MultiSelectDropdown } from "../../MultiSelectDropdown.tsx"
import { SegmentedToggle, type SegmentedToggleChoice } from "../../SegmentedToggle.tsx"
import { gearTypeLabels } from "./kitLabels.ts"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type AddKitItemFormProps = {
  planId: string
  // Sends the item. Resolves true when it was added, so the form can close.
  onAddItem: (newPlanGear: NewPlanGear) => Promise<boolean>
  onCancel: () => void
}

const sourceChoices: SegmentedToggleChoice<PlanGearSource>[] = [
  { value: "owned", label: "From my gear", iconName: "inventory_2" },
  { value: "rented", label: "Rented", iconName: "storefront" },
  { value: "borrowed", label: "Borrowed", iconName: "handshake" },
]

const typeChoices: DropdownSelectChoice<PlanGearType>[] = (
  ["camera", "lens", "mount_adapter", "other"] as const
).map((gearType) => ({
  value: gearType,
  label: gearTypeLabels[gearType],
}))

// The form behind the Kit tab's Add item button. An owned item is picked from
// the person's own gear, so its name and type come from the catalog. A rented
// or borrowed item is typed in, because it is not in the person's gear and a
// rental must never become a permanent item of theirs. A rental can carry a
// price and a currency code.
//
// The owned list is a multi-select, so a person packing for a shoot ticks every
// item they need and adds them in one go. The route adds one item per request,
// so the form sends the items one after another and stops at the first failure.
// The items already added then leave the owned list, and the rest stay ticked.
export function AddKitItemForm({ planId, onAddItem, onCancel }: AddKitItemFormProps) {
  const formId = useId()
  const [gearSource, setGearSource] = useState<PlanGearSource>("owned")
  const { content: ownedGearChoices, loadErrorMessage: ownedChoicesErrorMessage } = useLoadedPlanContent(
    planId,
    "gear",
    listOwnedGearChoices,
    "Your gear could not be loaded.",
  )
  const [selectedOwnedItemIds, setSelectedOwnedItemIds] = useState<string[]>([])
  const [displayName, setDisplayName] = useState("")
  const [gearType, setGearType] = useState<PlanGearType>("other")
  const [rentalCostText, setRentalCostText] = useState("")
  const [rentalCurrency, setRentalCurrency] = useState("USD")
  const { isSaving, save } = useConfirmedSave({ onSaved: onCancel })

  const ownedItemChoices: DropdownSelectChoice<string>[] = (ownedGearChoices ?? []).map((choice) => ({
    value: choice.item_id,
    label: choice.display_name,
  }))
  // An item that left the list (Claude added it to the plan) stops being selected.
  const selectedOwnedChoices = (ownedGearChoices ?? []).filter((choice) =>
    selectedOwnedItemIds.includes(choice.item_id),
  )
  const rentalCost = rentalCostText.trim() === "" ? null : Number(rentalCostText)
  const rentalCostIsValid = rentalCost === null || (Number.isFinite(rentalCost) && rentalCost >= 0)
  const currencyIsValid = /^[A-Za-z]{3}$/.test(rentalCurrency.trim())
  const typedItemIsComplete =
    displayName.trim() !== "" && rentalCostIsValid && (rentalCost === null || currencyIsValid)
  const canSubmit = gearSource === "owned" ? selectedOwnedChoices.length > 0 : typedItemIsComplete

  // One item for each ticked owned item, or the one typed rented or borrowed item.
  function buildNewPlanGears(): NewPlanGear[] {
    if (gearSource === "owned") {
      return selectedOwnedChoices.map((ownedChoice) => ({
        item_id: ownedChoice.item_id,
        display_name: ownedChoice.display_name,
        gear_type: ownedChoice.gear_type,
        gear_source: "owned",
        rental_cost: null,
        rental_currency: null,
      }))
    }
    const hasRentalCost = gearSource === "rented" && rentalCost !== null
    return [
      {
        item_id: null,
        display_name: displayName.trim(),
        gear_type: gearType,
        gear_source: gearSource,
        rental_cost: hasRentalCost ? rentalCost : null,
        rental_currency: hasRentalCost ? rentalCurrency.trim().toUpperCase() : null,
      },
    ]
  }

  async function submitItem(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (!canSubmit) {
      return
    }
    await save(async () => {
      for (const newPlanGear of buildNewPlanGears()) {
        const wasAdded = await onAddItem(newPlanGear)
        if (!wasAdded) {
          return false
        }
      }
      return true
    })
  }

  const ownedLabelId = `${formId}-owned`
  const typeLabelId = `${formId}-type`

  return (
    <form
      onSubmit={submitItem}
      className="flex flex-col gap-4 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-5 shadow-raised"
    >
      <SegmentedToggle ariaLabel="Where the item comes from" choices={sourceChoices} selectedValue={gearSource} onSelect={setGearSource} />
      {gearSource === "owned" ? (
        <div className="flex flex-col gap-2">
          <span id={ownedLabelId} className="eyebrow-label">
            Items from your gear
          </span>
          {ownedChoicesErrorMessage === null ? null : <ErrorMessage message={ownedChoicesErrorMessage} />}
          {ownedGearChoices !== null && ownedGearChoices.length === 0 ? (
            <p className="text-body-md text-on-surface-variant">
              Everything you own is already on this plan. Add gear on the Gear page, or add a rented or borrowed item.
            </p>
          ) : (
            <MultiSelectDropdown
              labelId={ownedLabelId}
              choices={ownedItemChoices}
              selectedValues={selectedOwnedItemIds}
              onChange={setSelectedOwnedItemIds}
              emptySelectionLabel="Choose items…"
              widthClassName="w-full max-w-md"
            />
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 page-medium:grid-cols-2">
          <label className="flex flex-col gap-2">
            <span className="eyebrow-label">Item name</span>
            <div className={textInputBoxClassName()}>
              <input
                type="text"
                value={displayName}
                maxLength={120}
                placeholder="Sigma 14mm f/1.8 Art"
                className={TEXT_INPUT_CLASS_NAME}
                onChange={(changeEvent) => setDisplayName(changeEvent.target.value)}
              />
            </div>
          </label>
          <div className="flex flex-col gap-2">
            <span id={typeLabelId} className="eyebrow-label">
              Type
            </span>
            <DropdownSelect
              labelId={typeLabelId}
              choices={typeChoices}
              selectedValue={gearType}
              onSelect={setGearType}
              widthClassName="w-full"
            />
          </div>
          {gearSource === "rented" ? (
            <>
              <label className="flex flex-col gap-2">
                <span className="eyebrow-label">
                  Rental price (optional)
                </span>
                <div className={textInputBoxClassName()}>
                  <input
                    type="text"
                    inputMode="decimal"
                    value={rentalCostText}
                    placeholder="45.00"
                    className={TEXT_INPUT_CLASS_NAME}
                    onChange={(changeEvent) => setRentalCostText(changeEvent.target.value)}
                  />
                </div>
              </label>
              <label className="flex flex-col gap-2">
                <span className="eyebrow-label">Currency</span>
                <div className={textInputBoxClassName()}>
                  <input
                    type="text"
                    value={rentalCurrency}
                    maxLength={3}
                    placeholder="USD"
                    className={`${TEXT_INPUT_CLASS_NAME} uppercase`}
                    onChange={(changeEvent) => setRentalCurrency(changeEvent.target.value)}
                  />
                </div>
              </label>
            </>
          ) : null}
        </div>
      )}
      <div className="flex items-center gap-3">
        <Button type="submit" disabled={!canSubmit || isSaving} className={PRIMARY_BUTTON_CLASS_NAME}>
          {gearSource === "owned" && selectedOwnedChoices.length > 1
            ? `Add ${selectedOwnedChoices.length} items`
            : "Add to kit"}
        </Button>
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
