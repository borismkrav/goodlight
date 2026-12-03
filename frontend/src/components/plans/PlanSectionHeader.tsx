import type { ReactNode } from "react"
import { PRIMARY_BUTTON_CLASS_NAME } from "../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../Button.tsx"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { AGENT_WORK_ICON_NAME } from "../agentWorkIcon.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { usePlanSectionContext } from "./planSectionContext.ts"

type PlanSectionHeaderProps = {
  description: string
  // Buttons on the right, such as the section's own Add button.
  actions?: ReactNode
  // The "Ask Claude" button: its label, the session's title, and the words sent as
  // the person's message. Leave out for a section Claude does not fill.
  // `summary` is the tooltip that says what pressing the button will do.
  // `unavailableReason` is set while Claude cannot do the job yet: the button is
  // disabled and the tooltip says what it waits for instead of the summary.
  askClaude?: {
    buttonLabel: string
    sessionName: string
    message: string
    summary?: string
    unavailableReason?: string
  }
  // Keeps the button row on screen, under the tab bar, while the tab scrolls.
  // The description scrolls away.
  isButtonRowSticky?: boolean
}

// The top of every plan tab: what the section is for, and its buttons under it.
// The tab bar already names the section, so there is no heading here. The
// buttons sit under the text, and not beside it, because the page shares the
// screen with the session panel and is often too narrow to hold both. One
// component gives every tab the same "Ask Claude" button.
//
// A sticky element only stays on screen while its parent is on screen. So when
// `isButtonRowSticky` is set, the description and the button row are rendered
// as direct children of the tab's own column, and not inside a wrapper that is
// only as tall as the header.
export function PlanSectionHeader({
  description,
  actions,
  askClaude,
  isButtonRowSticky = false,
}: PlanSectionHeaderProps) {
  const { canAskClaude, askClaude: openSessionWithMessage } = usePlanSectionContext()
  const buttonRowClassName = isButtonRowSticky
    ? "sticky top-plan-section-bar layer-sticky -mx-1 flex flex-wrap items-center gap-3 bg-surface-container-lowest/90 px-1 py-3 backdrop-blur-md"
    : "flex flex-wrap items-center gap-3"
  const tooltipLabel = askClaude?.unavailableReason ?? askClaude?.summary ?? ""
  const content = (
    <>
      <p className="max-w-2xl text-body-lg text-on-surface-variant">{description}</p>
      <div className={buttonRowClassName}>
        {askClaude === undefined ? null : (
          <HoverTooltip label={tooltipLabel} isDisabled={tooltipLabel === ""}>
            <Button
              type="button"
              disabled={!canAskClaude || askClaude.unavailableReason !== undefined}
              className={PRIMARY_BUTTON_CLASS_NAME}
              onClick={() => openSessionWithMessage(askClaude.sessionName, askClaude.message)}
            >
              <MaterialIcon size="md" name={AGENT_WORK_ICON_NAME} />
              <span>{askClaude.buttonLabel}</span>
            </Button>
          </HoverTooltip>
        )}
        {actions}
      </div>
    </>
  )
  return isButtonRowSticky ? content : <div className="flex flex-col gap-4">{content}</div>
}
