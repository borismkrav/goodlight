import { MAX_PLAN_ROLE_LENGTH } from "../../../api/participantTypes.ts"

// The last row of `commonPlanRoles`. It is not a role to store: picking it
// empties the field so the person can type their own role, because the word
// "Other" alone says nothing about what the person does on the shoot.
export const OTHER_PLAN_ROLE = "Other"

// The roles the People tab offers in its role dropdown, most common first. A
// role is free text on the plan, so this list is only a convenience: the person
// can type any role that is not here, and the API stores whatever fits in
// `MAX_PLAN_ROLE_LENGTH` characters.
export const commonPlanRoles: string[] = [
  "Model",
  "Client",
  "Assistant",
  "HMUA (hair and makeup artist)",
  "Hair stylist",
  "Makeup artist",
  "Wardrobe stylist",
  "Prop stylist",
  "Set designer",
  "Art director",
  "Creative director",
  "Producer",
  "Production assistant",
  "Location manager",
  "Lighting technician",
  "Digital tech",
  "Second shooter",
  "Videographer",
  "Retoucher",
  "Talent / Actor",
  "Legal guardian",
  "Parent / Chaperone",
  "Talent agent / Manager",
  "Brand representative",
  "Client representative",
  "Driver",
  "Catering",
  "Security",
  "Intern",
  OTHER_PLAN_ROLE,
]

// The role as it is sent: without spaces around it, and cut to the length the
// API accepts. The field also has a `maxLength`, so a cut only happens when text
// is pasted past it by a browser that ignores the limit.
export function trimmedPlanRoleOf(typedRole: string): string {
  return typedRole.trim().slice(0, MAX_PLAN_ROLE_LENGTH)
}

// True when the typed text is a role the API accepts: something other than
// spaces. A role is required, because a person on a shoot without a role says
// little.
export function isPlanRoleComplete(typedRole: string): boolean {
  return trimmedPlanRoleOf(typedRole) !== ""
}

// The common roles that match what the person has typed so far, ignoring case,
// in the order of `commonPlanRoles`. Empty text matches every role, so opening
// the empty field lists them all. A role that exactly equals the typed text is
// left out, because the person has already typed it and listing it again would
// only be a row that changes nothing.
export function suggestedPlanRolesFor(typedRole: string): string[] {
  const loweredTypedRole = typedRole.trim().toLowerCase()
  return commonPlanRoles.filter((commonRole) => {
    const loweredCommonRole = commonRole.toLowerCase()
    return loweredCommonRole.includes(loweredTypedRole) && loweredCommonRole !== loweredTypedRole
  })
}
