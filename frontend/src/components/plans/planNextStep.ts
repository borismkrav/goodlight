import { planStepOf } from "../../api/planStep.ts"
import type { Plan } from "../../api/types.ts"
import { isPlanGreyedOut } from "./planStatusLabels.ts"

// What the callout's button does: open the session where the assistant waits, or
// start a new plan from a failed plan's request. Null when the next step is on
// the page itself (the Set location and Scout Locations buttons) or when the
// person only has to wait.
export type PlanNextStepAction = "open_session" | "start_plan_from_request" | null

export type PlanNextStep = {
  // "stopped" for a failed plan, which is drawn as an error; "waiting" for a
  // plan that is waiting on the person or on the assistant.
  tone: "waiting" | "stopped"
  sentence: string
  action: PlanNextStepAction
}

// The tabs that stay locked until a location is approved, named once so every
// sentence lists them the same way.
const LOCKED_UNTIL_LOCATION = "Light & Weather, the Timeline and shot suggestions"

// The one sentence a plan shows above its tabs about what happens next, or null
// when nothing is waiting (an approved, past or archived plan). The plan page
// used to describe only what was locked ("Approve a location to see this
// chart"), so a person with a half-finished or failed plan could not tell what
// to do. One rule for every stage keeps the Overview and the locked tabs
// saying the same thing, because the callout sits above the tab bar.
export function planNextStepOf(plan: Plan): PlanNextStep | null {
  if (isPlanGreyedOut(plan)) {
    return null
  }
  const planStep = planStepOf(plan)
  if (planStep === "failed") {
    return {
      tone: "stopped",
      sentence: plan.failure_reason ?? "This plan stopped. Start a new plan from this request to try again.",
      action: "start_plan_from_request",
    }
  }
  if (planStep === "gathering_schedule") {
    const question = plan.follow_up_question
    const waitingSentence = "The assistant is waiting for your answer in the session before it can plan the day"
    return {
      tone: "waiting",
      sentence: question === null ? `${waitingSentence}.` : `${waitingSentence}: “${question}”`,
      action: "open_session",
    }
  }
  if (planStep === "started") {
    return {
      tone: "waiting",
      sentence: "The assistant is reading the date, time and place from your request.",
      action: null,
    }
  }
  if (planStep === "schedule_collected") {
    return {
      tone: "waiting",
      sentence: "Check the date, time and place in the session, and confirm them to continue.",
      action: "open_session",
    }
  }
  if (planStep === "schedule_confirmed") {
    return {
      tone: "waiting",
      sentence: `Next, choose where you will shoot: use Set location if you know the address, or Scout Locations for suggestions. ${LOCKED_UNTIL_LOCATION} open once a location is approved.`,
      action: null,
    }
  }
  if (planStep === "gathering_draft" || planStep === "draft_submitted") {
    return {
      tone: "waiting",
      sentence: `Approve one of the suggested places in the session to open ${LOCKED_UNTIL_LOCATION}.`,
      action: "open_session",
    }
  }
  return null
}
