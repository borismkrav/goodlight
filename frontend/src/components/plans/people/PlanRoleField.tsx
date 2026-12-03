import { AnimatePresence, motion } from "motion/react"
import { useId, useState, type KeyboardEvent } from "react"
import { MAX_PLAN_ROLE_LENGTH } from "../../../api/participantTypes.ts"
import { usePopoverMotionProps } from "../../../hooks/useOverlayMotion.ts"
import { MOTION_DURATION_SHORT_SECONDS, MOTION_EASE_STANDARD } from "../../../motionTokens.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { commonPlanRoles, OTHER_PLAN_ROLE, suggestedPlanRolesFor } from "./planRoles.ts"
import { useDurationSecondsUnlessReducedMotion } from "../../../hooks/useDurationSecondsUnlessReducedMotion.ts"

type PlanRoleFieldProps = {
  // The role as it will be saved. While "Other" is chosen it is the text typed in
  // the second box, and empty until something is typed there.
  role: string
  onRoleChange: (role: string) => void
  // The id the caller's `<label htmlFor>` points at.
  inputId: string
  // Focuses the field when it first appears, for the inline role editor.
  shouldFocusOnMount?: boolean
}

// The field where a person's role on the plan is typed: a text box with a list of
// common roles under it, such as Model, HMUA, and Assistant. The list filters as
// the person types, and picking a row fills the box. It is a suggestion list and
// not a fixed choice: any text up to `MAX_PLAN_ROLE_LENGTH` characters is a
// valid role, because creative productions use many roles no list could hold.
//
// Picking "Other" leaves "Other" in the box and opens a second box beside it. What
// is typed there is the role that is saved, so `onRoleChange` gets that text (empty
// until something is typed) and never the word "Other". Typing in the first box
// again, or picking another role from the list (which opens when the box gets focus),
// leaves the "Other" choice and closes the second box.
//
// The list opens when the person types, or presses the arrow button or the down
// arrow key, and when an empty box gets focus, so the person sees the choices
// at once. A box that already holds a role does not open it on focus, so the
// inline editor on a person's card does not cover its own Save button the moment
// it opens. The arrow keys move through it, Enter picks the highlighted row, and Escape closes
// it. Enter with no row highlighted is left alone, so it submits the form the
// field sits in. The list grows out of the box when it opens and fades when it
// closes, the arrow button turns over to match, and the second box for "Other"
// slides in. The mouse-down on a row is stopped, so the box keeps focus
// while the row is clicked and does not close the list before the click lands.
export function PlanRoleField({ role, onRoleChange, inputId, shouldFocusOnMount = false }: PlanRoleFieldProps) {
  const suggestionListId = useId()
  const popoverMotionProps = usePopoverMotionProps()
  const shortSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_SHORT_SECONDS)
  const [isListOpen, setIsListOpen] = useState(false)
  const [highlightedSuggestionIndex, setHighlightedSuggestionIndex] = useState(-1)
  const [isOtherChosen, setIsOtherChosen] = useState(false)
  const [otherRoleText, setOtherRoleText] = useState("")

  const roleBoxText = isOtherChosen ? OTHER_PLAN_ROLE : role
  // While "Other" is chosen the box holds the word "Other" only as a label, so
  // the list ignores it and offers every other role to switch to.
  const suggestedRoles = isOtherChosen
    ? commonPlanRoles.filter((commonRole) => commonRole !== OTHER_PLAN_ROLE)
    : suggestedPlanRolesFor(role)
  const isSuggestionListShown = isListOpen && suggestedRoles.length > 0
  const hasHighlightedSuggestion = highlightedSuggestionIndex >= 0 && highlightedSuggestionIndex < suggestedRoles.length

  function typeRole(typedRole: string) {
    setIsOtherChosen(false)
    onRoleChange(typedRole)
    setIsListOpen(true)
    setHighlightedSuggestionIndex(-1)
  }

  function pickSuggestedRole(pickedRole: string) {
    setIsListOpen(false)
    setHighlightedSuggestionIndex(-1)
    if (pickedRole === OTHER_PLAN_ROLE) {
      // "Other" is not a role to keep: the second box holds the real role.
      setIsOtherChosen(true)
      setOtherRoleText("")
      onRoleChange("")
      return
    }
    setIsOtherChosen(false)
    onRoleChange(pickedRole)
  }

  function typeOtherRole(typedRole: string) {
    setOtherRoleText(typedRole)
    onRoleChange(typedRole)
  }

  function moveHighlightOrPick(keyEvent: KeyboardEvent<HTMLInputElement>) {
    const lastSuggestionIndex = suggestedRoles.length - 1
    if (keyEvent.key === "ArrowDown") {
      keyEvent.preventDefault()
      setIsListOpen(true)
      setHighlightedSuggestionIndex(Math.min(highlightedSuggestionIndex + 1, lastSuggestionIndex))
      return
    }
    if (keyEvent.key === "ArrowUp" && isSuggestionListShown) {
      keyEvent.preventDefault()
      setHighlightedSuggestionIndex(Math.max(highlightedSuggestionIndex - 1, 0))
      return
    }
    if (keyEvent.key === "Enter" && isSuggestionListShown && hasHighlightedSuggestion) {
      keyEvent.preventDefault()
      pickSuggestedRole(suggestedRoles[highlightedSuggestionIndex])
      return
    }
    if (keyEvent.key === "Escape" && isSuggestionListShown) {
      // A dialog or an inline editor around the field closes on Escape too, so
      // the key is stopped here and only the list closes.
      keyEvent.stopPropagation()
      setIsListOpen(false)
    }
  }

  return (
    <div className="flex gap-3">
      <div className="relative min-w-0 flex-1">
        <div className={`${textInputBoxClassName()} gap-2`}>
          <input
            id={inputId}
            type="text"
            role="combobox"
            autoComplete="off"
            // The field is the only thing on screen that wants the keyboard when
            // the inline editor opens, so focusing it on mount is the point.
            autoFocus={shouldFocusOnMount}
            maxLength={MAX_PLAN_ROLE_LENGTH}
            aria-expanded={isSuggestionListShown}
            aria-controls={suggestionListId}
            aria-autocomplete="list"
            aria-activedescendant={
              hasHighlightedSuggestion ? `${suggestionListId}-${highlightedSuggestionIndex}` : undefined
            }
            placeholder="Model, HMUA, Assistant…"
            value={roleBoxText}
            onChange={(changeEvent) => typeRole(changeEvent.target.value)}
            onFocus={() => setIsListOpen(isOtherChosen || role.trim() === "")}
            onBlur={() => setIsListOpen(false)}
            onKeyDown={moveHighlightOrPick}
            className={TEXT_INPUT_CLASS_NAME}
          />
          <Button
            type="button"
            tabIndex={-1}
            aria-label={isSuggestionListShown ? "Hide common roles" : "Show common roles"}
            className="flex shrink-0 cursor-pointer items-center text-outline transition-colors hover:text-on-surface"
            onMouseDown={(mouseEvent) => mouseEvent.preventDefault()}
            onClick={() => setIsListOpen(!isListOpen)}
          >
            <motion.span
              className="inline-flex"
              initial={false}
              animate={{ rotate: isSuggestionListShown ? 180 : 0 }}
              transition={{ duration: shortSeconds, ease: MOTION_EASE_STANDARD }}
            >
              <MaterialIcon size="md" name="expand_more" />
            </motion.span>
          </Button>
        </div>
        <AnimatePresence>
          {isSuggestionListShown ? (
            <motion.ul
              key="suggestion-list"
              {...popoverMotionProps}
              id={suggestionListId}
              role="listbox"
              aria-label="Common roles"
              onMouseDown={(mouseEvent) => mouseEvent.preventDefault()}
              className="absolute top-full right-0 left-0 layer-menu mt-2 max-h-64 origin-top overflow-y-auto rounded-shape-sm border border-surface-container-high bg-surface-container p-1 shadow-floating"
            >
              {suggestedRoles.map((suggestedRole, suggestionIndex) => (
                <li
                  key={suggestedRole}
                  id={`${suggestionListId}-${suggestionIndex}`}
                  role="option"
                  aria-selected={suggestionIndex === highlightedSuggestionIndex}
                  onClick={() => pickSuggestedRole(suggestedRole)}
                  className={`cursor-pointer rounded-shape-xs px-3 py-2 text-body-md text-on-surface transition-colors hover:bg-surface-container-high ${
                    suggestionIndex === highlightedSuggestionIndex ? "bg-surface-container-high" : ""
                  }`}
                >
                  {suggestedRole}
                </li>
              ))}
            </motion.ul>
          ) : null}
        </AnimatePresence>
      </div>
      <AnimatePresence>
        {isOtherChosen ? (
          <motion.div
            key="other-role-box"
            initial={{ opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -8 }}
            transition={{ duration: shortSeconds, ease: MOTION_EASE_STANDARD }}
            className={`${textInputBoxClassName()} min-w-0 flex-1 gap-2`}
          >
            <input
              type="text"
              aria-label="Type the role"
              autoComplete="off"
              // The second box appears because the person picked "Other" to type
              // their own role, so it takes the keyboard when it opens.
              autoFocus
              maxLength={MAX_PLAN_ROLE_LENGTH}
              placeholder="Type the role"
              value={otherRoleText}
              onChange={(changeEvent) => typeOtherRole(changeEvent.target.value)}
              className={TEXT_INPUT_CLASS_NAME}
            />
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  )
}
