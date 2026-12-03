import { useState } from "react"
import { mostSpecificPlaceName, shootDateLabelOf, upcomingShootCountdownLabel } from "../../api/shootScheduleLabel.ts"
import type { PlanListItem } from "../../api/types.ts"
import { heroPhotoUrlFor } from "../PlanHero.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { PhotoTint } from "../PhotoTint.tsx"
import { PlanTitle, type PlanTitleEditor } from "../PlanTitle.tsx"
import { PlanOptionsMenuButton } from "./PlanOptionsMenuButton.tsx"
import type { PlanSort, PlanSortKey } from "./planSorting.ts"
import { isPlanGreyedOut, planListStatusOf, statusLabelFor, type PlanListStatus } from "./planStatusLabels.ts"
import { Button } from "../Button.tsx"
import { SegmentedToggle, type SegmentedToggleChoice } from "../SegmentedToggle.tsx"
import { TruncatedText } from "../TruncatedText.tsx"

export type PlanView = "list" | "cards" | "calendar"

const planViewChoices: SegmentedToggleChoice<PlanView>[] = [
  { value: "list", label: "List", iconName: "format_list_bulleted" },
  { value: "cards", label: "Cards", iconName: "grid_view" },
  { value: "calendar", label: "Calendar", iconName: "calendar_month" },
]

// Chip colors by the status a plan shows. The calendar uses the same colors, so a
// plan's chip looks the same in every view.
export const statusChipClassByPlanListStatus: Record<PlanListStatus, string> = {
  started: "bg-primary/15 text-primary",
  gathering_schedule: "bg-info/15 text-info",
  schedule_collected: "bg-primary/15 text-primary",
  schedule_confirmed: "bg-primary/15 text-primary",
  gathering_draft: "bg-outline/15 text-on-surface-variant",
  draft_submitted: "bg-outline/15 text-on-surface-variant",
  approved: "bg-tertiary/15 text-tertiary",
  failed: "bg-error/15 text-error",
  past: "bg-surface-variant/70 text-outline",
  archived: "bg-surface-variant/70 text-outline",
}

// The icon in front of the chip text. Only the two statuses that grey a plan out
// have one, so they read as set aside rather than as a stage.
const statusChipIconByPlanListStatus: Partial<Record<PlanListStatus, string>> = {
  past: "history",
  archived: "inventory_2",
}

const thumbnailClassNames = [
  "bg-gradient-to-br from-primary/80 to-thumbnail-plum",
  "bg-gradient-to-br from-thumbnail-teal to-surface-container-lowest",
  "bg-gradient-to-br from-thumbnail-rose to-surface",
]

// The sub text under a plan's title in both the card and the list row: only the place and the shoot day, and only the ones the
// plan has. An empty string means there is nothing to show, so the card draws no line.
function locationAndDateLine(plan: PlanListItem): string {
  const placeLabel = plan.shoot_schedule ? mostSpecificPlaceName(plan.shoot_schedule) : null
  const lineParts = [placeLabel, shootDateLabel(plan)].filter(
    (linePart): linePart is string => linePart !== null && linePart.length > 0,
  )
  return lineParts.join(" · ")
}

// The plan's shoot day as every screen shows it, such as "Thu, Dec 24, 2026". Null
// when the plan has no schedule yet or none of them name a day.
function shootDateLabel(plan: PlanListItem): string | null {
  return plan.shoot_schedule === null ? null : shootDateLabelOf(plan.shoot_schedule)
}

// The countdown under a row's date, such as "In 9 days". Null when the plan has no
// schedule or no ISO shoot date, or the shoot is past or more than 14 days away.
function upcomingShootCountdownLabelOf(plan: PlanListItem): string | null {
  return plan.shoot_schedule === null ? null : upcomingShootCountdownLabel(plan.shoot_schedule, new Date())
}

function thumbnailClassName(planIndex: number): string {
  const thumbnailIndex = planIndex % thumbnailClassNames.length
  return thumbnailClassNames[thumbnailIndex]
}

// The chip with the plan's status: its stage, or "Archived" or "Past".
function StatusChip({ plan }: { plan: PlanListItem }) {
  const planListStatus = planListStatusOf(plan)
  const chipIconName = statusChipIconByPlanListStatus[planListStatus]
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-label-md ${statusChipClassByPlanListStatus[planListStatus]}`}
    >
      {chipIconName === undefined ? null : <MaterialIcon size="xs" name={chipIconName} />}
      {statusLabelFor(planListStatus)}
    </span>
  )
}

// Shows the same photo as the plan's hero. The gradient is the fallback
// while the plan has no photo or the photo fails to load.
function PlanThumbnail({
  plan,
  planIndex,
  className,
  fallbackClassName,
}: {
  plan: PlanListItem
  planIndex: number
  // The size and shape of the box, shared by the photo and the gradient.
  className: string
  // How the gradient lays out its icon. The photo fills the whole box with no padding.
  fallbackClassName: string
}) {
  const heroPhotoUrl = heroPhotoUrlFor(plan)
  const [failedPhotoUrl, setFailedPhotoUrl] = useState<string | null>(null)
  if (heroPhotoUrl !== null && heroPhotoUrl !== failedPhotoUrl) {
    return (
      <div className={`relative overflow-hidden ${className}`}>
        <img
          alt=""
          className="h-full w-full object-cover object-center"
          src={heroPhotoUrl}
          onError={() => setFailedPhotoUrl(heroPhotoUrl)}
        />
        <PhotoTint />
      </div>
    )
  }
  return (
    <div className={`${thumbnailClassName(planIndex)} ${className} ${fallbackClassName}`}>
      <MaterialIcon size="md" name="photo_camera" className="text-on-photo/80" />
    </div>
  )
}

type PlanRowProps = {
  plan: PlanListItem
  planIndex: number
  titleEditor: PlanTitleEditor
  onOpenPlan: (planId: string) => void
}

// The props of one row or one card. The plans page builds them once per plan
// and hands them to whichever view is showing.
export type PlanListRowProps = PlanRowProps & {
  isArchivePending: boolean
  isOptionsMenuOpen: boolean
  onArchivePlan: (plan: PlanListItem) => void
  onToggleOptionsMenu: (planId: string) => void
  onCloseOptionsMenu: () => void
  onAskToExportPlan: (plan: PlanListItem) => void
  onAskToDeletePlan: (plan: PlanListItem) => void
}

export const deleteConfirmButtonClassName =
  "flex cursor-pointer items-center gap-2 h-control-md rounded-shape-sm bg-error px-4 text-body-md font-medium text-on-error shadow-raised transition-colors hover:bg-error/90"

export const showArchivedButtonClassName =
  "flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm border border-transparent bg-surface-container-low px-4 text-label-md font-medium text-on-surface transition-colors hover:border-surface-container-high hover:bg-surface-container"

// The width of the image column and the space after it. The list header uses the
// same classes so the "Concept" title lines up with the text in each row.
export const planImageColumnClassName = "mr-4 w-12 shrink-0"

export const planRowActionsClassName = "flex w-18 shrink-0 items-center justify-end gap-1"

function PlanListRowActions({
  isArchived,
  isArchivePending,
  isOptionsMenuOpen,
  onArchivePlan,
  onToggleOptionsMenu,
  onCloseOptionsMenu,
  onAskToExportPlan,
  onAskToDeletePlan,
}: {
  isArchived: boolean
  isArchivePending: boolean
  isOptionsMenuOpen: boolean
  onArchivePlan: () => void
  onToggleOptionsMenu: () => void
  onCloseOptionsMenu: () => void
  onAskToExportPlan: () => void
  onAskToDeletePlan: () => void
}) {
  return (
    <span className={planRowActionsClassName}>
      <PlanOptionsMenuButton
        isOpen={isOptionsMenuOpen}
        isArchived={isArchived}
        isArchivePending={isArchivePending}
        onToggle={onToggleOptionsMenu}
        onClose={onCloseOptionsMenu}
        onExportPlan={onAskToExportPlan}
        onArchivePlan={onArchivePlan}
        onDeletePlan={onAskToDeletePlan}
      />
      <MaterialIcon
        size="md"
        name="chevron_right"
        className="ml-1 text-outline transition-all group-hover:translate-x-0.5 group-hover:text-on-surface"
      />
    </span>
  )
}

export function PlanListRow({
  plan,
  planIndex,
  titleEditor,
  onOpenPlan,
  isArchivePending,
  isOptionsMenuOpen,
  onArchivePlan,
  onToggleOptionsMenu,
  onCloseOptionsMenu,
  onAskToExportPlan,
  onAskToDeletePlan,
}: PlanListRowProps) {
  const isEditingPlanName = titleEditor.editingPlanId === plan.plan_id
  // Archived and past plans are greyed out and show an icon in place of the photo.
  const planIsGreyedOut = isPlanGreyedOut(plan)
  const greyedOutIconName = plan.is_archived ? "archive" : "history"
  const rowClassName = planIsGreyedOut
    ? "group flex cursor-pointer items-center justify-between border-t border-surface-container-high/40 bg-surface-container-lowest/60 px-4 py-3 opacity-75 page-medium:px-6 transition-colors duration-short hover:bg-surface-container-low"
    : "group flex cursor-pointer items-center justify-between border-t border-surface-container-high px-4 py-3 page-medium:px-6 transition-colors duration-short hover:bg-surface-container-low"
  const titleClassName = planIsGreyedOut
    ? "text-title-md font-medium text-outline"
    : "text-title-md font-medium text-on-surface"
  const detailClassName = planIsGreyedOut
    ? "mt-1 block text-body-md text-outline/80"
    : "mt-1 block text-body-md text-on-surface-variant"
  const placeLabel = (plan.shoot_schedule ? mostSpecificPlaceName(plan.shoot_schedule) : null) ?? ""
  const countdownLabel = upcomingShootCountdownLabelOf(plan)
  return (
    <div
      role="link"
      tabIndex={isEditingPlanName ? -1 : 0}
      className={rowClassName}
      onClick={() => onOpenPlan(plan.plan_id)}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Enter") {
          keyEvent.preventDefault()
          onOpenPlan(plan.plan_id)
        }
      }}
    >
      <span className={`${planImageColumnClassName} flex items-center`}>
        {planIsGreyedOut ? (
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-shape-sm bg-surface-container-high">
            <MaterialIcon size="md" name={greyedOutIconName} className="text-outline" />
          </span>
        ) : (
          <PlanThumbnail
            plan={plan}
            planIndex={planIndex}
            className="h-12 w-12 shrink-0 rounded-shape-sm"
            fallbackClassName="flex items-center justify-center"
          />
        )}
      </span>
      <span className="min-w-0 flex-1 pr-4">
        <span className="flex min-w-0 items-center gap-2">
          <PlanTitle plan={plan} titleEditor={titleEditor} titleClassName={titleClassName} />
        </span>
        {placeLabel.length > 0 ? <TruncatedText text={placeLabel} className={detailClassName} /> : null}
        <span className="mt-2 flex flex-wrap items-center gap-2 page-expanded:hidden">
          <span className="text-body-sm text-outline">{shootDateLabel(plan)}</span>
          <StatusChip plan={plan} />
        </span>
      </span>
      <span className="flex shrink-0 items-center">
        <span className="hidden w-40 text-left page-expanded:block">
          <span className="block text-body-md text-outline">{shootDateLabel(plan)}</span>
          {countdownLabel === null ? null : (
            <span className="mt-1 block text-body-sm text-outline/80">{countdownLabel}</span>
          )}
        </span>
        <span className="hidden w-44 text-left page-expanded:block">
          <StatusChip plan={plan} />
        </span>
        <PlanListRowActions
          isArchived={plan.is_archived}
          isArchivePending={isArchivePending}
          isOptionsMenuOpen={isOptionsMenuOpen}
          onArchivePlan={() => onArchivePlan(plan)}
          onToggleOptionsMenu={() => onToggleOptionsMenu(plan.plan_id)}
          onCloseOptionsMenu={onCloseOptionsMenu}
          onAskToExportPlan={() => onAskToExportPlan(plan)}
          onAskToDeletePlan={() => onAskToDeletePlan(plan)}
        />
      </span>
    </div>
  )
}

export function PlanCard({
  plan,
  planIndex,
  titleEditor,
  onOpenPlan,
  isArchivePending,
  isOptionsMenuOpen,
  onArchivePlan,
  onToggleOptionsMenu,
  onCloseOptionsMenu,
  onAskToExportPlan,
  onAskToDeletePlan,
}: PlanListRowProps) {
  const isEditingPlanName = titleEditor.editingPlanId === plan.plan_id
  const detailLine = locationAndDateLine(plan)
  return (
    <div
      role="link"
      tabIndex={isEditingPlanName ? -1 : 0}
      className="flex cursor-pointer flex-col overflow-hidden rounded-shape-md border border-surface-container-high bg-surface-container transition-colors hover:border-primary/40"
      onClick={() => onOpenPlan(plan.plan_id)}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Enter") {
          keyEvent.preventDefault()
          onOpenPlan(plan.plan_id)
        }
      }}
    >
      <PlanThumbnail
        plan={plan}
        planIndex={planIndex}
        className="aspect-[16/9]"
        fallbackClassName="flex items-end p-3"
      />
      <span className="flex flex-1 flex-col px-3 py-3">
        <PlanTitle plan={plan} titleEditor={titleEditor} />
        {detailLine.length > 0 ? (
          <TruncatedText text={detailLine} className="mt-1 block text-body-md text-on-surface-variant" />
        ) : null}
        <span className="mt-auto flex items-center justify-between gap-2 pt-2">
          <StatusChip plan={plan} />
          <span className="flex shrink-0 items-center gap-1">
            <PlanOptionsMenuButton
              isOpen={isOptionsMenuOpen}
              placement="floating"
              isArchived={plan.is_archived}
              isArchivePending={isArchivePending}
              onToggle={() => onToggleOptionsMenu(plan.plan_id)}
              onClose={onCloseOptionsMenu}
              onExportPlan={() => onAskToExportPlan(plan)}
              onArchivePlan={() => onArchivePlan(plan)}
              onDeletePlan={() => onAskToDeletePlan(plan)}
            />
          </span>
        </span>
      </span>
    </div>
  )
}

// A three-way switch between the list, the cards and the calendar, drawn by the
// shared `SegmentedToggle` so it looks and slides like every other switch.
export function PlanViewToggle({
  planView,
  onPlanViewChange,
}: {
  planView: PlanView
  onPlanViewChange: (planView: PlanView) => void
}) {
  return (
    <SegmentedToggle
      ariaLabel="Plan view"
      choices={planViewChoices}
      selectedValue={planView}
      onSelect={onPlanViewChange}
    />
  )
}

type SortableHeaderProps = {
  label: string
  sortKey: PlanSortKey
  planSort: PlanSort | null
  onSortClick: (sortKey: PlanSortKey) => void
}

// A column title that sorts the list when pressed. `aria-sort` is only valid on a
// table column header, and the plan list is built from divs and not a table, so
// the current order is written into the button's name instead: "Sort by Date,
// sorted ascending". The name still contains the visible label.
export function SortableHeader({ label, sortKey, planSort, onSortClick }: SortableHeaderProps) {
  const activeDirection = planSort !== null && planSort.sortKey === sortKey ? planSort.direction : null
  const sortState = activeDirection === null ? null : activeDirection === "asc" ? "ascending" : "descending"
  const arrowName = activeDirection === "desc" ? "arrow_downward" : "arrow_upward"
  return (
    <Button
      type="button"
      aria-label={sortState === null ? `Sort by ${label}` : `Sort by ${label}, sorted ${sortState}`}
      className="group inline-flex cursor-pointer items-center gap-1 uppercase tracking-wider"
      onClick={() => onSortClick(sortKey)}
    >
      <span>{label}</span>
      <MaterialIcon
        size="xs"
        name={arrowName}
        className={activeDirection === null ? "opacity-0 group-hover:opacity-40" : ""}
      />
    </Button>
  )
}
