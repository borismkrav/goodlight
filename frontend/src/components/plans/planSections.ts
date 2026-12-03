// The parts of a plan. Each one is a tab on the plan page and its own address
// under `/plans/:planId`, so a tab can be linked to and survives a reload.
// Overview lives at the plan's own address, so every existing link to a plan
// still opens it.
export type PlanSectionKey =
  | "overview"
  | "conditions"
  | "shots"
  | "day"
  | "kit"
  | "moodboard"
  | "people"
  | "notes"

// Every section except Overview. Overview has no page of its own, so the
// route list and `planSectionPages` are keyed by this narrower type.
export type PlanTabSectionKey = Exclude<PlanSectionKey, "overview">

// The sections that can be printed after the cover page: every tab. Overview is
// the cover, so it is always printed and is not one of them.
export type PrintableSectionKey = PlanTabSectionKey

export type PlanSection = {
  key: PlanSectionKey
  label: string
  iconName: string
  // The part of the address after `/plans/:planId/`. Empty for Overview.
  pathSegment: string
}

export const planSections: PlanSection[] = [
  { key: "overview", label: "Overview", iconName: "dashboard", pathSegment: "" },
  { key: "moodboard", label: "Moodboard", iconName: "palette", pathSegment: "moodboard" },
  { key: "people", label: "People", iconName: "groups", pathSegment: "people" },
  { key: "kit", label: "Kit", iconName: "backpack", pathSegment: "kit" },
  { key: "shots", label: "Shot List", iconName: "photo_library", pathSegment: "shots" },
  { key: "day", label: "Timeline", iconName: "schedule", pathSegment: "day" },
  { key: "conditions", label: "Light & Weather", iconName: "wb_twilight", pathSegment: "conditions" },
  { key: "notes", label: "Notes", iconName: "edit_note", pathSegment: "notes" },
]

// Narrows a section to one that opens its own page, so a caller can look its
// page up in `planSectionPages` without a cast. The export dialog uses it too,
// because every tab can be printed.
export function isPlanTabSection(section: PlanSection): section is PlanSection & { key: PlanTabSectionKey } {
  return section.key !== "overview"
}

// Matches a plan's address with or without a section after it:
// `/plans/abc` and `/plans/abc/shots` both give `/plans/abc`.
const PLAN_PAGE_PATH_PATTERN = /^\/plans\/[^/]+/

export function planSectionPathFor({ planId, section }: { planId: string; section: PlanSection }): string {
  const planPagePath = `/plans/${planId}`
  if (section.pathSegment === "") {
    return planPagePath
  }
  return `${planPagePath}/${section.pathSegment}`
}

// The section that has this key. A link on the Overview, such as "View
// timeline", names the tab it opens by key, and this turns the key into the
// section that `planSectionPathFor` takes. Every
// key is in `planSections`, so a missing one is a programming mistake.
export function planSectionOfKey(sectionKey: PlanSectionKey): PlanSection {
  const section = planSections.find((candidateSection) => candidateSection.key === sectionKey)
  if (section === undefined) {
    throw new Error(`There is no plan section with the key ${sectionKey}.`)
  }
  return section
}

// The plan page's own address with the tab removed. Everything that asks
// "which plan is on screen" compares this, not the full address: the sidebar's
// highlighted row, leaving a deleted plan, the page fade, and the sidebar
// reload. Without it, opening the Shots tab would count as leaving the plan.
// Any address that is not a plan page comes back unchanged.
export function stripPlanSectionFromPathname(pathname: string): string {
  const planPagePathMatch = PLAN_PAGE_PATH_PATTERN.exec(pathname)
  if (planPagePathMatch === null) {
    return pathname
  }
  return planPagePathMatch[0]
}
