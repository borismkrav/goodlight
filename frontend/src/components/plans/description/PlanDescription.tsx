import { useState } from "react"
import type { Plan } from "../../../api/types.ts"
import { PlanDescriptionEditor } from "./PlanDescriptionEditor.tsx"
import { PlanDescriptionView } from "./PlanDescriptionView.tsx"

type PlanDescriptionProps = {
  plan: Plan
}

// The plan's optional description, a row of the Overview tab under the hero.
// It is in view mode, where the person reads the text, until they press the
// pencil, which opens edit mode. Leaving edit mode, by Save or Cancel, goes
// back to view mode, which then draws the plan's stored description.
export function PlanDescription({ plan }: PlanDescriptionProps) {
  const [isEditing, setIsEditing] = useState(false)

  return (
    <section aria-label="Description">
      {isEditing ? (
        <PlanDescriptionEditor
          planId={plan.plan_id}
          descriptionJson={plan.description_json}
          descriptionRevision={plan.description_revision}
          onClose={() => setIsEditing(false)}
        />
      ) : (
        <PlanDescriptionView descriptionJson={plan.description_json} onStartEditing={() => setIsEditing(true)} />
      )}
    </section>
  )
}
