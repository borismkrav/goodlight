// The two shared button looks: an amber primary button for the action that
// saves, and a quiet secondary button for every other action. Every form uses
// them, so the buttons look the same across the app.
export const SECONDARY_BUTTON_CLASS_NAME =
  "flex h-control-md shrink-0 cursor-pointer items-center gap-2 rounded-shape-sm bg-surface-container-high px-4 text-label-lg text-on-surface transition-colors hover:bg-surface-bright disabled:cursor-not-allowed disabled:opacity-60"

export const PRIMARY_BUTTON_CLASS_NAME =
  "flex h-control-md shrink-0 cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 text-label-lg text-on-primary-container transition-colors hover:bg-primary-container/90 disabled:cursor-not-allowed disabled:opacity-60"
