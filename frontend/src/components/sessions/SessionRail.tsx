import { useState } from "react"
import type { Session, Plan } from "../../api/types.ts"
import type { SessionArchiver } from "../../hooks/useSessionArchiver.ts"
import type { SessionNameEditor } from "../../hooks/useSessionNameEditor.ts"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { InlineNameInput } from "../PlanTitle.tsx"
import { ScrollArea } from "../ScrollArea.tsx"
import { isPlanReadOnly } from "./sessionRules.ts"
import { formatCostUsd } from "../SessionCost.tsx"
import { Button } from "../Button.tsx"
import { TruncatedText } from "../TruncatedText.tsx"

type SessionRailProps = {
  // The sessions the filter and the search box keep, newest first, or null while
  // the first list loads.
  sessions: Session[] | null
  listErrorMessage: string | null
  // The session open in the panel, or null for the New Plan draft or no session.
  activeSessionId: string | null
  // True while the New Plan draft is open and the filter lists sessions with no
  // plan, so the draft shows as the newest row.
  showDraftRow: boolean
  // The plan on screen, which decides whether its sessions are read-only. Sessions of
  // other plans are only greyed when they are archived.
  routePlan: Plan | null
  nameEditor: SessionNameEditor
  archiver: SessionArchiver
  searchText: string
  onSearchTextChange: (searchText: string) => void
  onSelectSession: (session: Session) => void
  // Opens a new empty session and selects it.
  onCreateSession: () => void
  isCreatingSession: boolean
  createSessionErrorMessage: string | null
}

type SessionRailItemProps = {
  session: Session
  isActive: boolean
  isReadOnly: boolean
  nameEditor: SessionNameEditor
  isArchivePending: boolean
  onToggleArchived: () => void
  onSelect: () => void
}

function SessionBadge({ iconName, label }: { iconName: string; label: string }) {
  return (
    <span className="mt-1 inline-flex items-center gap-1 rounded-shape-xs bg-surface-container-high px-2 eyebrow-label">
      <MaterialIcon size="xs" name={iconName} />
      {label}
    </span>
  )
}

// The plan a session belongs to, under the session's name, or "General" for a session
// with no plan. A long plan name is cut off, and hovering it shows all of it.
function SessionPlanLabel({ planName }: { planName: string | null }) {
  const planLabel = planName ?? "General"
  return (
    <span className="flex min-w-0 items-center gap-1 text-body-sm text-outline">
      <MaterialIcon size="xs" name={planName === null ? "auto_awesome" : "photo_camera"} className="shrink-0" />
      <TruncatedText text={planLabel} />
    </span>
  )
}

// The New Plan draft as the newest row. It has no name, cost, or actions yet,
// because nothing is stored until the first message.
function DraftRailItem() {
  return (
    <div aria-current className="rounded-shape-sm border border-primary/40 bg-surface-container p-3 shadow-raised">
      <TruncatedText text="New Plan" className="block text-label-md font-semibold text-primary" />
      <SessionPlanLabel planName={null} />
    </div>
  )
}

function SessionRailItem({
  session,
  isActive,
  isReadOnly,
  nameEditor,
  isArchivePending,
  onToggleArchived,
  onSelect,
}: SessionRailItemProps) {
  const isEditing = nameEditor.editingId === session.session_id
  const archiveLabel = session.is_archived ? "Restore session" : "Archive session"
  const itemClassName = isActive
    ? "border-primary/40 bg-surface-container shadow-raised"
    : "border-transparent bg-surface-container-low/50 hover:border-surface-container-high hover:bg-surface-container"
  const nameClassName = isReadOnly
    ? "text-outline"
    : isActive
      ? "font-semibold text-primary"
      : "font-medium text-on-surface"
  // A click anywhere on the row opens the session. For the keyboard, the name is
  // the button that opens it; the row itself is not a button, because it holds
  // the rename and archive buttons, and a control inside another control is not
  // announced by a screen reader.
  return (
    <div
      className={`group relative cursor-pointer rounded-shape-sm border p-3 transition-all ${itemClassName} ${
        isReadOnly ? "opacity-75" : ""
      }`}
      onClick={onSelect}
    >
      {isEditing ? (
        <>
          <InlineNameInput
            ariaLabel="Session name"
            className="text-label-md"
            maxLength={100}
            draftName={nameEditor.draftName}
            onDraftNameChange={nameEditor.setDraftName}
            onSave={() => void nameEditor.save()}
            onCancel={nameEditor.cancel}
          />
          {nameEditor.nameSaveError ? (
            <span className="mt-2 block" onClick={(clickEvent) => clickEvent.stopPropagation()}>
              <ErrorMessage message={nameEditor.nameSaveError} onRetry={() => void nameEditor.save()} />
            </span>
          ) : null}
        </>
      ) : (
        <div className="flex items-start justify-between gap-1">
          {/* A long session name is cut off, and hovering it shows all of it. */}
          <Button
            type="button"
            aria-current={isActive}
            className="min-w-0 cursor-pointer rounded-shape-xs text-left"
            onClick={(clickEvent) => {
              clickEvent.stopPropagation()
              onSelect()
            }}
          >
            <TruncatedText text={session.session_name} className={`block min-w-0 text-label-md ${nameClassName}`} />
          </Button>
          {/* The buttons are taller than the name line; -my-1 stops them from stretching the row. */}
          <div className="-my-1 flex shrink-0 items-center gap-2">
            <HoverTooltip label="Rename session">
              <Button
                type="button"
                aria-label={`Edit ${session.session_name}`}
                className="shrink-0 rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100 hover:text-on-surface"
                onClick={(clickEvent) => {
                  clickEvent.stopPropagation()
                  nameEditor.startEditing(session.session_id, session.session_name)
                }}
              >
                <MaterialIcon size="xs" name="edit" />
              </Button>
            </HoverTooltip>
            <HoverTooltip label={archiveLabel}>
              <Button
                type="button"
                aria-label={`${archiveLabel}: ${session.session_name}`}
                disabled={isArchivePending}
                className="shrink-0 rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100 hover:text-on-surface disabled:cursor-wait disabled:opacity-50"
                onClick={(clickEvent) => {
                  clickEvent.stopPropagation()
                  onToggleArchived()
                }}
              >
                <MaterialIcon size="xs" name={session.is_archived ? "unarchive" : "archive"} />
              </Button>
            </HoverTooltip>
          </div>
        </div>
      )}
      <SessionPlanLabel planName={session.plan_name} />
      {session.is_archived ? (
        <SessionBadge iconName="inventory_2" label="Archived" />
      ) : isReadOnly ? (
        <SessionBadge iconName="lock" label="Read-only" />
      ) : null}
      <div className="mt-1 flex items-center justify-end font-mono text-body-sm text-outline">
        <span className={isActive ? "font-medium text-primary" : ""}>{formatCostUsd(session.cost_usd)}</span>
      </div>
    </div>
  )
}

// The session rail beside the open session: a row with the "Show archived" toggle and
// the New button, a search box that narrows the list to sessions whose title or
// text matches, and one row per session. The panel's filter decides which sessions
// are listed. Each row says which plan the session
// belongs to. A read-only session is greyed like an archived plan. Archived sessions
// are hidden until "Show archived" is on, including the session that is open.
export function SessionRail({
  sessions,
  listErrorMessage,
  activeSessionId,
  showDraftRow,
  routePlan,
  nameEditor,
  archiver,
  searchText,
  onSearchTextChange,
  onSelectSession,
  onCreateSession,
  isCreatingSession,
  createSessionErrorMessage,
}: SessionRailProps) {
  const [showArchivedSessions, setShowArchivedSessions] = useState(false)
  const listedSessions = sessions ?? []
  const shownSessions = listedSessions.filter(
    (session) => showArchivedSessions || !session.is_archived,
  )
  const archivedSessionCount = listedSessions.filter((session) => session.is_archived).length
  const shownCount = shownSessions.length + (showDraftRow ? 1 : 0)
  const isSearching = searchText.trim().length > 0

  function isRowReadOnly(session: Session): boolean {
    if (session.is_archived) {
      return true
    }
    return routePlan !== null && session.plan_id === routePlan.plan_id && isPlanReadOnly(routePlan)
  }

  return (
    <aside
      aria-label="Sessions"
      className="flex w-session-list-rail shrink-0 flex-col border-r border-surface-container-high/60 bg-surface-container-lowest/60"
    >
      <div className="space-y-3 border-b border-surface-container-high/50 p-3">
        <div className="flex items-center gap-2">
          <Button
            type="button"
            aria-pressed={showArchivedSessions}
            className={`flex cursor-pointer items-center gap-1 rounded-shape-sm border px-2 py-1 text-label-md font-medium transition-colors hover:bg-surface-container ${
              showArchivedSessions ? "border-primary/40 text-primary" : "border-transparent text-outline"
            }`}
            onClick={() => setShowArchivedSessions(!showArchivedSessions)}
          >
            <MaterialIcon size="xs" name="archive" />
            Show archived
            <span className="font-mono">{archivedSessionCount}</span>
          </Button>
          <HoverTooltip label="New session" className="ml-auto inline-flex">
            <Button
              type="button"
              disabled={isCreatingSession}
              className="flex cursor-pointer items-center gap-1 rounded-shape-sm border border-primary/30 bg-primary-container/20 px-2 py-1 text-label-md font-medium text-primary transition-colors hover:bg-primary-container/30 disabled:cursor-wait disabled:opacity-50"
              onClick={onCreateSession}
            >
              <MaterialIcon size="xs" name="add" />
              {isCreatingSession ? "Creating…" : "New"}
            </Button>
          </HoverTooltip>
        </div>
        {createSessionErrorMessage ? <ErrorMessage message={createSessionErrorMessage} /> : null}
        <div className="relative flex items-center">
          <MaterialIcon size="sm" name="search" className="absolute left-2 text-outline" />
          <input
            type="text"
            aria-label="Search sessions"
            placeholder="Search sessions..."
            className="h-control-sm w-full rounded-shape-sm border border-transparent bg-surface-container-high/70 pr-2 pl-7 text-body-sm text-on-surface placeholder:text-outline/70 focus:border-primary/30 focus:ring-1 focus:ring-primary/40 focus:outline-none"
            value={searchText}
            onChange={(changeEvent) => onSearchTextChange(changeEvent.target.value)}
          />
        </div>
      </div>
      <ScrollArea className="flex-1 space-y-2 p-2">
        {showDraftRow ? <DraftRailItem /> : null}
        {shownSessions.map((session) => (
          <SessionRailItem
            key={session.session_id}
            session={session}
            isActive={session.session_id === activeSessionId}
            isReadOnly={isRowReadOnly(session)}
            nameEditor={nameEditor}
            isArchivePending={archiver.archivingSessionId === session.session_id}
            onToggleArchived={() => void archiver.toggleArchived(session)}
            onSelect={() => onSelectSession(session)}
          />
        ))}
        {listErrorMessage ? <ErrorMessage message={listErrorMessage} /> : null}
        {archiver.archiveErrorMessage ? <ErrorMessage message={archiver.archiveErrorMessage} /> : null}
        {sessions !== null && shownCount === 0 ? (
          <p className="px-2 py-3 text-body-md text-outline">
            {listedSessions.length > 0
              ? "Archived sessions are hidden. Show archived to see them."
              : isSearching
                ? "No sessions match."
                : "No sessions yet."}
          </p>
        ) : null}
      </ScrollArea>
    </aside>
  )
}
