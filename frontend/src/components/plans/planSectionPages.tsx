import type { ReactElement } from "react"
import { PlanConditionsTab } from "./PlanConditionsTab.tsx"
import { TimelineTab } from "./day/TimelineTab.tsx"
import { PlanKitTab } from "./kit/PlanKitTab.tsx"
import { PlanMoodboardTab } from "./moodboard/PlanMoodboardTab.tsx"
import { PlanNotesTab } from "./notes/PlanNotesTab.tsx"
import { PlanPeopleTab } from "./people/PlanPeopleTab.tsx"
import { PlanShotsTab } from "./shots/PlanShotsTab.tsx"
import type { PlanTabSectionKey } from "./planSections.ts"

// The page each tab opens, except Overview, which is the plan's own address.
export const planSectionPages: Record<PlanTabSectionKey, ReactElement> = {
  conditions: <PlanConditionsTab />,
  shots: <PlanShotsTab />,
  day: <TimelineTab />,
  kit: <PlanKitTab />,
  moodboard: <PlanMoodboardTab />,
  people: <PlanPeopleTab />,
  notes: <PlanNotesTab />,
}
