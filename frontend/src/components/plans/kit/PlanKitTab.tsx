import { useState } from "react"
import { usePlanGear } from "../../../hooks/usePlanGear.ts"
import type { PlanGear } from "../../../api/planGearTypes.ts"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { AddItemButton, EmptyListMessage } from "../PlanItemParts.tsx"
import { PlanSectionHeader } from "../PlanSectionHeader.tsx"
import { usePlanSectionContext } from "../planSectionContext.ts"
import { AddKitItemForm } from "./AddKitItemForm.tsx"
import { KitItemCard } from "./KitItemCard.tsx"
import { RemoveKitItemDialog } from "./RemoveKitItemDialog.tsx"
import { ClaudeSuggestionsSection } from "../ClaudeSuggestionsSection.tsx"

const ASK_CLAUDE_FOR_GEAR_MESSAGE =
  "What gear should I bring for this shoot? Suggest items for the kit list, using what I own first."

// An item the person asked to remove, waiting for their answer in the dialog.
type PendingRemoval = {
  planGear: PlanGear
  // How many shots plan the item, or null when that could not be read.
  shotCount: number | null
}

type KitItemGridProps = {
  planGear: PlanGear[]
  onAccept: (planGearId: string) => void
  onRequestRemoval: (planGear: PlanGear) => void
}

function KitItemGrid({ planGear, onAccept, onRequestRemoval }: KitItemGridProps) {
  return (
    <div className="layout-grid *:col-span-4">
      {planGear.map((item) => (
        <KitItemCard
          key={item.plan_gear_id}
          planGear={item}
          onAccept={() => onAccept(item.plan_gear_id)}
          onRemove={() => onRequestRemoval(item)}
        />
      ))}
    </div>
  )
}

// The Kit tab: the gear this shoot uses. Claude's suggestions wait at the top as
// dashed cards the person accepts or dismisses, and the accepted items are the
// kit list. An item can be owned, rented, or borrowed, and a rented or borrowed
// item never joins the person's own gear. Removing an item also takes it off the
// shots that planned it, so when a shot uses the item the person is asked first.
export function PlanKitTab() {
  const { plan } = usePlanSectionContext()
  const { planGear, loadErrorMessage, actionErrorMessage, addItem, changeItemStatus, readShotCountOf } = usePlanGear(
    plan.plan_id,
  )
  const [isAddFormOpen, setIsAddFormOpen] = useState(false)
  const [pendingRemoval, setPendingRemoval] = useState<PendingRemoval | null>(null)
  const [isRemovalPending, setIsRemovalPending] = useState(false)

  const suggestedItems = (planGear ?? []).filter((item) => item.plan_gear_status === "suggested")
  const acceptedItems = (planGear ?? []).filter((item) => item.plan_gear_status === "accepted")

  function acceptItem(planGearId: string) {
    void changeItemStatus(planGearId, "accepted")
  }

  // Removes the item at once when no shot plans it, and asks first when one does
  // (or when that could not be read), because the shots lose the item too.
  async function requestRemoval(planGearToRemove: PlanGear) {
    const shotCount = await readShotCountOf(planGearToRemove.plan_gear_id)
    if (shotCount === 0) {
      await changeItemStatus(planGearToRemove.plan_gear_id, "removed")
      return
    }
    setPendingRemoval({ planGear: planGearToRemove, shotCount })
  }

  async function confirmRemoval(removal: PendingRemoval) {
    setIsRemovalPending(true)
    await changeItemStatus(removal.planGear.plan_gear_id, "removed")
    setIsRemovalPending(false)
    setPendingRemoval(null)
  }

  return (
    <div className="flex flex-col gap-6">
      <PlanSectionHeader
        description="The gear for this shoot, whether you own it, rent it, or borrow it. Rentals stay on this plan and never join your own gear."
        askClaude={{
          buttonLabel: "Suggest gear",
          sessionName: "Gear for this shoot",
          message: ASK_CLAUDE_FOR_GEAR_MESSAGE,
        }}
        actions={<AddItemButton label="Add item" onPress={() => setIsAddFormOpen(true)} />}
      />
      {loadErrorMessage === null ? null : <ErrorMessage message={loadErrorMessage} />}
      {actionErrorMessage === null ? null : <ErrorMessage message={actionErrorMessage} />}
      {isAddFormOpen ? (
        <AddKitItemForm planId={plan.plan_id} onAddItem={addItem} onCancel={() => setIsAddFormOpen(false)} />
      ) : null}
      {suggestedItems.length > 0 ? (
        <ClaudeSuggestionsSection suggestionCount={suggestedItems.length}>
          <KitItemGrid planGear={suggestedItems} onAccept={acceptItem} onRequestRemoval={(item) => void requestRemoval(item)} />
        </ClaudeSuggestionsSection>
      ) : null}
      <section className="flex flex-col gap-3" aria-label="Kit list">
        <h3 className="eyebrow-label">
          On the kit list · {acceptedItems.length}
        </h3>
        {planGear === null && loadErrorMessage === null ? (
          <p className="text-body-md text-outline">Loading the kit list…</p>
        ) : null}
        {planGear !== null && acceptedItems.length === 0 ? (
          <EmptyListMessage>
            Nothing on the kit list yet. Ask Claude to suggest gear for this shoot, or add an item yourself.
          </EmptyListMessage>
        ) : (
          <KitItemGrid planGear={acceptedItems} onAccept={acceptItem} onRequestRemoval={(item) => void requestRemoval(item)} />
        )}
      </section>
      {pendingRemoval === null ? null : (
        <RemoveKitItemDialog
          planGear={pendingRemoval.planGear}
          shotCount={pendingRemoval.shotCount}
          isPending={isRemovalPending}
          onCancel={() => setPendingRemoval(null)}
          onConfirm={() => void confirmRemoval(pendingRemoval)}
        />
      )}
    </div>
  )
}
