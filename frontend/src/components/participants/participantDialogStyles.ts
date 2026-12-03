import { textInputBoxClassName } from "../../pages/settings/settingsTextInputClassNames.ts"

// The panel of the contact form and of the contact details dialog, so the two
// look the same when one replaces the other.
export const PARTICIPANT_DIALOG_PANEL_CLASS_NAME =
  "relative flex max-h-full w-full max-w-2xl flex-col rounded-shape-lg border border-surface-container-high bg-surface-container shadow-overlay"

// The scrolling middle of those dialogs, between the header and the footer.
export const PARTICIPANT_DIALOG_BODY_CLASS_NAME = "flex min-h-0 flex-1 flex-col gap-6 px-6 py-5"

// The contact dialog is drawn on `bg-surface-container`, which is also the
// default background of a settings text field, so a default field would not
// stand out from the dialog. Its fields use the lowest surface instead. The
// name fields and the channel rows both call this, so every field in the dialog
// looks the same.
export function dialogTextInputBoxClassName(): string {
  return textInputBoxClassName({ backgroundClassName: "bg-surface-container-lowest" })
}
