import { useAcceptedPlanGearCount } from "../../hooks/usePlanGear.ts"
import { usePlanNoteCount } from "../../hooks/usePlanNotes.ts"
import { usePlanParticipantCount } from "../../hooks/usePlanParticipants.ts"
import { usePlanReferenceCount } from "../../hooks/usePlanReferences.ts"
import { useAcceptedShotCount } from "../../hooks/useShots.ts"
import { useAcceptedTimelineEntryCount } from "../../hooks/useTimeline.ts"
import { CountChip } from "../CountChip.tsx"
import type { PlanSectionKey } from "./planSections.ts"

type PlanSectionCountProps = {
  planId: string
}

// The chip for a count that is still loading or is zero is left out, so the tab
// bar never shows a wrong number or a "0".
function SectionCountChip({ count }: { count: number | null }) {
  return count === null || count === 0 ? null : <CountChip label={count} />
}

function KitTabCount({ planId }: PlanSectionCountProps) {
  return <SectionCountChip count={useAcceptedPlanGearCount(planId)} />
}

function ShotsTabCount({ planId }: PlanSectionCountProps) {
  return <SectionCountChip count={useAcceptedShotCount(planId)} />
}

function MoodboardTabCount({ planId }: PlanSectionCountProps) {
  return <SectionCountChip count={usePlanReferenceCount(planId)} />
}

function NotesTabCount({ planId }: PlanSectionCountProps) {
  return <SectionCountChip count={usePlanNoteCount(planId)} />
}

function PeopleTabCount({ planId }: PlanSectionCountProps) {
  return <SectionCountChip count={usePlanParticipantCount(planId)} />
}

function DayTabCount({ planId }: PlanSectionCountProps) {
  return <SectionCountChip count={useAcceptedTimelineEntryCount(planId)} />
}

// The count chip a tab shows in the tab bar, or nothing for a tab with none.
// Each count is its own component because it loads its own rows with a hook,
// and a hook cannot be called conditionally inside the tab bar's loop.
export function PlanSectionCount({ sectionKey, planId }: PlanSectionCountProps & { sectionKey: PlanSectionKey }) {
  switch (sectionKey) {
    case "shots":
      return <ShotsTabCount planId={planId} />
    case "day":
      return <DayTabCount planId={planId} />
    case "kit":
      return <KitTabCount planId={planId} />
    case "moodboard":
      return <MoodboardTabCount planId={planId} />
    case "people":
      return <PeopleTabCount planId={planId} />
    case "notes":
      return <NotesTabCount planId={planId} />
    case "overview":
    case "conditions":
      return null
    default: {
      const unhandledSectionKey: never = sectionKey
      return unhandledSectionKey
    }
  }
}
