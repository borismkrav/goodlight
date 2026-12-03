import { useId, useRef, useState } from "react"
import { enterShootLocation } from "../../api/planClient.ts"
import { searchAddresses } from "../../api/placeClient.ts"
import { formatNameWithAddress } from "../../api/shootScheduleLabel.ts"
import type { AddressSuggestion } from "../../api/types.ts"
import { useSessionPanel } from "../../contexts/sessionPanelContext.ts"
import { useCloseOnOutsidePointerDown } from "../../hooks/useCloseOnOutsidePointerDown.ts"
import { useSaveRequest } from "../../hooks/useSaveRequest.ts"
import { Button } from "../Button.tsx"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { PlaceSearchCombobox } from "../PlaceSearchCombobox.tsx"
import { buildTypedAddressSuggestion } from "./typedAddressSuggestion.ts"

// One line for a suggestion: a landmark's name followed by its address, or just
// the address when it already starts with the name, as a plain street address does.
function addressLabelOf(addressSuggestion: AddressSuggestion): string {
  return formatNameWithAddress(addressSuggestion.place_name, addressSuggestion.formatted_address)
}

// The "Use what I typed" choice under the suggestions, for a real address the
// search does not know. Module level so the combobox gets the same function on
// every render.
function buildTypedAddressChoice(typedAddress: string, foundSuggestions: AddressSuggestion[]) {
  return buildTypedAddressSuggestion(typedAddress, foundSuggestions, addressLabelOf)
}

type EnterLocationPopoverProps = {
  planId: string
  // Which edge of the trigger's wrapper the popover lines up with, as Tailwind
  // classes. A trigger at the right end of its row needs the popover's right edge
  // on its right edge, or the popover runs past the page.
  horizontalPositionClassName?: string
  onClose: () => void
}

// The "Enter location" popover on the plan Overview. It opens right under the
// button that was pressed: the Change location button on the shoot details card, or the
// pencil on the Location fact, so it also replaces a location that is already
// approved. The caller makes the button's wrapper `relative`, because this
// popover is positioned against that wrapper. The person types an address or a
// landmark, picks one of the suggestions, or the last choice that keeps the text
// exactly as typed (for a real address the search does not know), and presses the confirm button, which
// makes it the plan's approved location without scouting. While the schedule is
// still being collected in the session, nothing is approved yet: the pick becomes
// the schedule's place, which is the way out when the search could not find the
// place the person typed. The server stores the
// picked suggestion as it was shown, and the plan it returns is shown everywhere
// through the session panel, the same way a schedule edit is. A refusal, such as a
// location search that is still running, stays in the popover so the person can
// read it. Escape, the close button, or a press outside the popover closes it
// without a change, except while a save is running.
export function EnterLocationPopover({
  planId,
  horizontalPositionClassName = "left-0",
  onClose,
}: EnterLocationPopoverProps) {
  const { showUpdatedPlan, reloadSession } = useSessionPanel()
  const triggerWrapperRef = useRef<HTMLElement | null>(null)
  const addressInputId = useId()
  const [pickedAddress, setPickedAddress] = useState<AddressSuggestion | null>(null)
  const { isSaving, saveErrorMessage, save } = useSaveRequest({ failureMessage: "The location could not be saved." })

  function closeUnlessSaving() {
    if (!isSaving) {
      onClose()
    }
  }

  // The button that opens the popover is outside the popover. If the popover
  // were the only container, a press on that button would close it at the start
  // of the press, and the button's click would open it again. So the container is
  // the wrapper the caller made `relative`, which holds the button and the popover.
  useCloseOnOutsidePointerDown({
    isActive: true,
    containerRefs: [triggerWrapperRef],
    onPointerDownOutside: closeUnlessSaving,
  })

  async function saveEnteredLocation() {
    if (pickedAddress === null) {
      return
    }
    await save(async () => {
      const updatedPlan = await enterShootLocation(planId, pickedAddress)
      showUpdatedPlan(updatedPlan)
      if (updatedPlan.plan_status === "shoot_schedule") {
        // The schedule is still collected, so the server added the person's pick
        // and maybe a new question to the plan's first session.
        await reloadSession(updatedPlan.sessions[0].session_id)
      }
      onClose()
    })
  }

  return (
    <div
      ref={(popoverElement) => {
        triggerWrapperRef.current = popoverElement?.parentElement ?? null
      }}
      role="group"
      aria-label="Enter location"
      className={`absolute top-full ${horizontalPositionClassName} layer-menu mt-2 flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-high p-4 text-left shadow-floating backdrop-blur-xl`}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Escape") {
          keyEvent.preventDefault()
          closeUnlessSaving()
        }
      }}
    >
      <label htmlFor={addressInputId} className="block text-body-md text-on-surface-variant">
        Type the address or the landmark of your shoot and pick it from the list. If your address is
        not listed, pick “Use as typed” at the end of the list.
      </label>
      <PlaceSearchCombobox
        inputId={addressInputId}
        placeholder="Search for an address or a landmark"
        selectedSuggestion={pickedAddress}
        onSelectedSuggestionChange={setPickedAddress}
        searchSuggestions={searchAddresses}
        suggestionLabelOf={addressLabelOf}
        clearButtonLabel="Clear address"
        noMatchesText="No addresses match. Add the city so the address can be placed on the map."
        searchFailedText="Addresses could not be loaded."
        buildTypedTextSuggestion={buildTypedAddressChoice}
      />
      {saveErrorMessage ? <ErrorMessage message={saveErrorMessage} /> : null}
      <Button
        type="button"
        disabled={pickedAddress === null || isSaving}
        className="flex cursor-pointer items-center justify-center gap-2 rounded-shape-sm bg-primary-container px-4 h-control-md text-body-md font-medium text-on-primary-container transition-colors hover:bg-primary-fixed-dim disabled:cursor-not-allowed disabled:opacity-60"
        onClick={() => void saveEnteredLocation()}
      >
        <MaterialIcon size="md" name="check" />
        <span>{isSaving ? "Saving…" : "Use this location"}</span>
      </Button>
    </div>
  )
}
