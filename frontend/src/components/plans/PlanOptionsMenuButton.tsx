import { OptionsMenuButton, type OptionsMenuPlacement } from "../OptionsMenuButton.tsx"

type PlanOptionsMenuButtonProps = {
  isOpen: boolean
  placement?: OptionsMenuPlacement
  isArchived: boolean
  isArchivePending: boolean
  onToggle: () => void
  onClose: () => void
  onExportPlan: () => void
  onArchivePlan: () => void
  onDeletePlan: () => void
}

// The ellipsis button of a plan. The plans list, the plan cards, and the left
// nav all show this, so a plan's menu holds the same items everywhere: export,
// archive (or restore, for an archived plan), and delete. The button and the
// menu itself are the shared `OptionsMenuButton`.
export function PlanOptionsMenuButton({
  isOpen,
  placement = "below-button",
  isArchived,
  isArchivePending,
  onToggle,
  onClose,
  onExportPlan,
  onArchivePlan,
  onDeletePlan,
}: PlanOptionsMenuButtonProps) {
  return (
    <OptionsMenuButton
      isOpen={isOpen}
      placement={placement}
      menuItems={[
        { label: "Export as PDF", iconName: "picture_as_pdf", onSelect: onExportPlan },
        {
          label: isArchived ? "Restore plan" : "Archive plan",
          iconName: isArchived ? "unarchive" : "archive",
          isDisabled: isArchivePending,
          disabledReason: "Another change is still saving",
          onSelect: onArchivePlan,
        },
        { label: "Delete plan", iconName: "delete", isDestructive: true, onSelect: onDeletePlan },
      ]}
      onToggle={onToggle}
      onClose={onClose}
    />
  )
}
