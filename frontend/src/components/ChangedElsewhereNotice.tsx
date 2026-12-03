import { Button } from "./Button.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

type ChangedElsewhereNoticeProps = {
  // The API's sentence, such as "This note was changed in another tab or window
  // since you opened it."
  message: string
  // Replaces the person's words with the version the other tab saved.
  onLoadNewerVersion: () => void
  // Saves the person's words over the version the other tab saved.
  onKeepMyVersion: () => void
  // True while one of the two choices is running, so neither runs twice.
  isBusy: boolean
}

const choiceButtonClassName =
  "inline-flex h-control-sm shrink-0 cursor-pointer items-center gap-1 rounded-shape-sm border border-error/30 bg-transparent px-3 text-label-md text-error transition-colors hover:border-error/50 hover:bg-error/10 hover:text-on-error-container disabled:cursor-wait disabled:opacity-50"

// Shown when a save was refused because another tab or window saved the same
// note or description first. Without it the second tab used to replace the
// first tab's words with no warning. The person's words stay in the editor, and
// the person decides which version wins. It looks like `ErrorMessage`, so every
// problem with a save reads as one kind of callout.
export function ChangedElsewhereNotice({
  message,
  onLoadNewerVersion,
  onKeepMyVersion,
  isBusy,
}: ChangedElsewhereNoticeProps) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-shape-sm border border-error/20 bg-error-container/20 px-4 py-3 shadow-raised backdrop-blur-sm page-medium:flex-row page-medium:items-center page-medium:justify-between"
    >
      <div className="flex min-w-0 items-center gap-3">
        <MaterialIcon size="md" name="sync_problem" className="shrink-0 text-error" />
        <span className="text-body-md font-medium text-error">{message} Your words are still here.</span>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <Button type="button" disabled={isBusy} onClick={onLoadNewerVersion} className={choiceButtonClassName}>
          <MaterialIcon size="xs" name="download" />
          <span>Load the newer version</span>
        </Button>
        <Button type="button" disabled={isBusy} onClick={onKeepMyVersion} className={choiceButtonClassName}>
          <MaterialIcon size="xs" name="upload" />
          <span>Keep my version</span>
        </Button>
      </div>
    </div>
  )
}
