import { AnimatePresence } from "motion/react"
import { useState } from "react"
import { usePlanParticipants } from "../../../hooks/usePlanParticipants.ts"
import { participantSearchPartsOf } from "../../../participants/participantNames.ts"
import { namePartsMatchSearchText } from "../../../searchText.ts"
import { AnimatedErrorMessage } from "../../AnimatedErrorMessage.tsx"
import { Collapsible } from "../../Collapsible.tsx"
import { SearchInput } from "../../SearchInput.tsx"
import { SlidingListItem } from "../../SlidingListItem.tsx"
import { AddItemButton, EmptyListMessage } from "../PlanItemParts.tsx"
import { PlanSectionHeader } from "../PlanSectionHeader.tsx"
import { usePlanSectionContext } from "../planSectionContext.ts"
import { AddPlanParticipantForm } from "./AddPlanParticipantForm.tsx"
import { EmptySetIllustration } from "./EmptySetIllustration.tsx"
import { PlanParticipantCard } from "./PlanParticipantCard.tsx"

// The People tab: everyone on this shoot, such as the models, the client, and the
// crew, each with the role they have on it and how to reach them. People come
// from the person's own contact list, so someone who works on many shoots is
// saved once and added to each plan. A role belongs to the plan and not to the
// contact, so the same person can be the model on one shoot and the assistant on
// another. Removing someone here takes them off this plan only; deleting a
// contact is done on the Contacts page. A find box above the cards matches a
// person's names, notes, contact addresses and role, so a crew of 25 can be
// searched (`namePartsMatchSearchText`, the same rule as the Contacts page).
// A plan with nobody on it shows the `EmptySetIllustration` drawing instead.
//
// What changes on the tab is animated with the `motion` library: the Add people
// form and the messages grow open and collapse, and a person's card fades in when
// they are added and out when they are removed while the other cards slide. The
// space above each block is padding inside its animated box (`pt-6`), because a
// flex gap would appear all at once.
export function PlanPeopleTab() {
  const { plan } = usePlanSectionContext()
  const { planParticipants, loadErrorMessage, actionErrorMessage, addParticipants, changeRole, removeParticipant } =
    usePlanParticipants(plan.plan_id)
  const [isAddFormOpen, setIsAddFormOpen] = useState(false)
  const [searchText, setSearchText] = useState("")

  const allPlanParticipants = planParticipants ?? []
  const participantIdsOnPlan = allPlanParticipants.map((planParticipant) => planParticipant.participant_id)
  const matchingPlanParticipants = allPlanParticipants.filter((planParticipant) =>
    namePartsMatchSearchText(searchText, [...participantSearchPartsOf(planParticipant), planParticipant.plan_role]),
  )

  return (
    <div className="flex flex-col">
      <PlanSectionHeader
        description="Everyone on this shoot, with the role each one has and how to reach them. Add people from your contacts, or create a new contact as you go, then give each person a role."
        actions={<AddItemButton label="Add people" onPress={() => setIsAddFormOpen(true)} />}
      />
      <AnimatedErrorMessage message={loadErrorMessage} topSpacingClassName="pt-6" />
      <AnimatedErrorMessage message={actionErrorMessage} topSpacingClassName="pt-6" />
      <Collapsible isOpen={isAddFormOpen}>
        <div className="pt-6">
          <AddPlanParticipantForm
            participantIdsOnPlan={participantIdsOnPlan}
            onAddParticipants={addParticipants}
            onClose={() => setIsAddFormOpen(false)}
          />
        </div>
      </Collapsible>
      <section className="flex flex-col gap-3 pt-6" aria-label="People on this plan">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="eyebrow-label">
            On this shoot · {planParticipants?.length ?? 0}
          </h3>
          {allPlanParticipants.length > 0 ? (
            <SearchInput
              searchText={searchText}
              onSearchTextChange={setSearchText}
              placeholder="Find a person…"
              ariaLabel="Find a person on this plan"
            />
          ) : null}
        </div>
        {planParticipants === null && loadErrorMessage === null ? (
          <p className="text-body-md text-outline">Loading the people…</p>
        ) : null}
        {planParticipants !== null && planParticipants.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-shape-md border border-dashed border-surface-container-high px-6 py-10 text-center">
            <div className="mb-4">
              <EmptySetIllustration />
            </div>
            <h4 className="text-title-lg font-medium tracking-tight text-on-surface">Empty set</h4>
            <p className="mt-2 max-w-sm text-body-lg text-on-surface-variant">
              Nobody is on this shoot yet. Add the model, the client, and your crew, so everyone&apos;s role and contact
              details are in one place.
            </p>
          </div>
        ) : null}
        {planParticipants !== null && planParticipants.length > 0 && matchingPlanParticipants.length === 0 ? (
          <EmptyListMessage>No one on this shoot matches your search.</EmptyListMessage>
        ) : null}
        {planParticipants !== null && matchingPlanParticipants.length > 0 ? (
          <div className="relative layout-grid *:col-span-4">
            <AnimatePresence mode="popLayout" initial={false}>
              {matchingPlanParticipants.map((planParticipant) => (
                <SlidingListItem key={planParticipant.plan_participant_id} className="flex">
                  <PlanParticipantCard
                    planParticipant={planParticipant}
                    onChangeRole={changeRole}
                    onRemove={(planParticipantId) => void removeParticipant(planParticipantId)}
                  />
                </SlidingListItem>
              ))}
            </AnimatePresence>
          </div>
        ) : null}
      </section>
    </div>
  )
}
