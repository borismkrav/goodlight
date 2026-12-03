import { isPlanRoleComplete } from "./planRoles.ts"

// One row of the Add people form: a contact and the role that contact will have
// on the plan, both possibly not chosen yet. `draftId` is only the row's own
// key in the form, so React keeps each row's state when another row is removed.
// `participantId` is an empty string until a contact is chosen.
export type PlanParticipantDraft = {
  draftId: string
  participantId: string
  role: string
}

// True when the person has touched neither box of the row. A blank row is not a
// mistake, so it never needs an explanation; it is just not added.
export function isDraftBlank(draft: PlanParticipantDraft): boolean {
  return draft.participantId === "" && draft.role.trim() === ""
}

// True when the row has both a contact and a role, which is everything the API
// needs to put the person on the plan. The plan must never hold a person without
// a role, and a role without a person has nothing to attach to.
export function isDraftComplete(draft: PlanParticipantDraft): boolean {
  return draft.participantId !== "" && isPlanRoleComplete(draft.role)
}

// The sentence that says why Add to plan is greyed out, or null when at least one
// row is complete and the button can be pressed. Rows that are only partly filled
// are explained first, because the person has started them and most likely meant
// to finish them: a row with a role and no contact asks for the contact, and a
// row with a contact and no role names the contact. When every row is blank the
// sentence says what to fill in. The first partly filled row, in the order the
// rows are on screen, is the one reported.
export function describeWhyNothingCanBeAdded(
  drafts: PlanParticipantDraft[],
  nameOfParticipant: (participantId: string) => string,
): string | null {
  if (drafts.some(isDraftComplete)) {
    return null
  }
  const partlyFilledDraft = drafts.find((draft) => !isDraftBlank(draft))
  if (partlyFilledDraft === undefined) {
    return "Choose a contact and a role for at least one person."
  }
  if (partlyFilledDraft.participantId === "") {
    return `Choose a contact for the role "${partlyFilledDraft.role.trim()}".`
  }
  return `Choose a role for ${nameOfParticipant(partlyFilledDraft.participantId)}.`
}
