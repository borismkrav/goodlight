import { useState } from "react"
import { Button } from "../../components/Button.tsx"
import { Collapsible } from "../../components/Collapsible.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { PhotoPlaceholder } from "../../components/PhotoPlaceholder.tsx"
import { PersonAvatar } from "../../components/profiles/PersonAvatar.tsx"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"

// The words in the mockup. They are made-up sample copy for a picture of the
// app, not a plan the person owns, so nothing here is fetched. The agent name,
// the agent avatar and the person's own avatar are the real ones, because they
// are the person's own choices on the Agent and My Profile pages.
const PREVIEW_PLAN_NAME = "Miami architecture shoot"

const PREVIEW_SIDEBAR_ICON_NAMES = ["event_note", "backpack", "settings"]

const PREVIEW_PLAN_TABS = [
  { label: "Overview", isActive: true },
  { label: "Light & Weather", isActive: false },
  { label: "Shot List", isActive: false },
  { label: "Timeline", isActive: false },
  { label: "Kit", isActive: false },
]

const PREVIEW_SHOOT_FACTS = [
  { iconName: "photo_camera", label: "Subject", value: "Architecture" },
  { iconName: "calendar_month", label: "Date", value: "Sat, Nov 14" },
  { iconName: "schedule", label: "Time", value: "16:42" },
  { iconName: "location_on", label: "Place", value: "Wynwood" },
]

const PREVIEW_USER_MESSAGE = "Can we move the shoot to sunset?"
const PREVIEW_AGENT_MESSAGE = "Sunset is at 17:41 that day. I can start the shoot at 16:42, so you have golden light."
const PREVIEW_SCHEDULE_PROPOSAL_TITLE = "New shoot time"
const PREVIEW_SCHEDULE_PROPOSAL_DETAIL = "Sat, Nov 14 · 16:42"

// These class names are copied from the screens the mockup imitates
// (`AppShell`, `PlanSectionBar`, `ReplyComposer`), so a color
// role looks the same here as it does in the app.
const ACTIVE_SIDEBAR_ITEM_CLASS_NAME = "bg-primary-container/15 text-primary ring-1 ring-primary-container/25"
const INACTIVE_SIDEBAR_ITEM_CLASS_NAME = "text-on-surface-variant"
const ACTIVE_TAB_CLASS_NAME = "border-primary-container text-primary"
const INACTIVE_TAB_CLASS_NAME = "border-transparent text-on-surface-variant"
const PRIMARY_BUTTON_HOVERS_TO_SECONDARY_CLASS_NAME =
  "bg-primary-container text-on-primary-container shadow-raised transition-colors duration-short ease-standard hover:bg-secondary"
const PRIMARY_BUTTON_HOVERS_TO_LIGHTER_PRIMARY_CLASS_NAME =
  "bg-primary-container text-on-primary-container shadow-raised transition-colors duration-short ease-standard hover:bg-primary-fixed-dim"
const NEUTRAL_BUTTON_CLASS_NAME =
  "bg-surface-container-high text-on-surface shadow-raised transition-colors duration-short ease-standard hover:bg-surface-bright"
const FACT_ICON_CLASS_NAME =
  "flex size-9 shrink-0 items-center justify-center rounded-shape-sm border border-primary/20 bg-primary-container/15 text-primary"

// The narrow column of icons on the left of the mockup, with Plans selected.
function PreviewSidebar() {
  return (
    <div className="hidden w-14 shrink-0 flex-col items-center gap-2 border-r border-surface-container-high bg-surface-container-lowest py-3 page-medium:flex">
      {PREVIEW_SIDEBAR_ICON_NAMES.map((iconName, iconIndex) => (
        <span
          key={iconName}
          className={`flex size-control-md items-center justify-center rounded-shape-sm ${iconIndex === 0 ? ACTIVE_SIDEBAR_ITEM_CLASS_NAME : INACTIVE_SIDEBAR_ITEM_CLASS_NAME}`}
        >
          <MaterialIcon size="md" name={iconName} />
        </span>
      ))}
    </div>
  )
}

// The plan on the left of the session: the title, a photo with its toggle, the tab
// bar, the shoot facts and the Next step card.
function PreviewPlanOverview() {
  return (
    <div className="@container flex min-w-0 flex-1 flex-col gap-4 bg-surface-container-lowest p-4">
      <h3 className="text-title-lg font-semibold text-on-surface">{PREVIEW_PLAN_NAME}</h3>

      <div className="relative h-24 overflow-hidden rounded-shape-md shadow-raised">
        <PhotoPlaceholder iconSize="lg" />
        <div className="absolute inset-0 bg-gradient-to-t from-surface-container-lowest via-surface-container-lowest/40 to-transparent" />
        <span className="absolute top-2 right-2 inline-flex items-center gap-1 rounded-full bg-primary-container/20 px-3 py-1 text-label-md font-medium text-primary shadow-raised">
          <MaterialIcon size="sm" name="location_city" />
          Show city
        </span>
      </div>

      <div className="flex items-center gap-1 border-b border-surface-container-high">
        {PREVIEW_PLAN_TABS.map((tab) => (
          <span
            key={tab.label}
            className={`border-b-2 px-3 py-3 text-label-lg font-medium ${tab.isActive ? ACTIVE_TAB_CLASS_NAME : INACTIVE_TAB_CLASS_NAME}`}
          >
            {tab.label}
          </span>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-shape-md bg-surface-container-low p-4 shadow-raised">
        {PREVIEW_SHOOT_FACTS.map((shootFact) => (
          <div key={shootFact.label} className="flex items-center gap-3">
            <span className={FACT_ICON_CLASS_NAME}>
              <MaterialIcon size="md" name={shootFact.iconName} />
            </span>
            <div>
              <div className="eyebrow-label">{shootFact.label}</div>
              <div className="text-body-md font-semibold text-on-surface">{shootFact.value}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="flex flex-col gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-4 shadow-raised">
        <span className="self-start rounded-shape-xs border border-primary/20 bg-primary-container/15 px-2 py-1 text-label-md font-semibold tracking-wider text-primary uppercase">
          Next step
        </span>
        <h4 className="text-title-md font-semibold text-on-surface">Review your options</h4>
        <p className="text-body-md text-on-surface-variant">Approve a location in the side panel, or ask for something different.</p>
        <div className="flex flex-wrap items-center gap-3">
          <span
            className={`inline-flex h-control-md items-center gap-2 rounded-shape-sm px-4 text-label-lg font-medium ${PRIMARY_BUTTON_HOVERS_TO_LIGHTER_PRIMARY_CLASS_NAME}`}
          >
            <MaterialIcon size="md" name="explore" />
            Scout Locations
          </span>
          <span className={`inline-flex h-control-md items-center gap-2 rounded-shape-sm px-4 text-label-lg font-medium ${NEUTRAL_BUTTON_CLASS_NAME}`}>
            <MaterialIcon size="md" name="chat" className="text-primary" />
            Open session
          </span>
        </div>
      </div>
    </div>
  )
}

// The session panel on the right: its tab, one message from the person, one reply
// from the agent with a proposal card, and the reply box.
function PreviewSessionPanel() {
  const person = useSelectedPerson()
  return (
    <div className="flex flex-col border-t border-surface-container-high bg-surface-container-low page-medium:w-80 page-medium:shrink-0 page-medium:border-t-0 page-medium:border-l">
      <div className="flex items-center gap-4 border-b border-surface-container-high/60 bg-surface-container/70 px-4 pt-3">
        <span className="flex items-center gap-2 border-b-2 border-primary pb-3 text-label-lg font-semibold text-primary">
          <MaterialIcon size="md" name="chat" />
          Session
        </span>
      </div>

      <div className="flex flex-1 flex-col gap-4 bg-surface-container-low/40 p-4">
        <div className="flex flex-col items-end gap-2">
          <div className="flex items-center gap-2">
            <span className="text-label-lg font-semibold text-on-surface">You</span>
            <PersonAvatar person={person} />
          </div>
          <p className="rounded-shape-lg rounded-tr-shape-xs bg-surface-container-high px-4 py-3 text-body-md text-on-surface shadow-raised">
            {PREVIEW_USER_MESSAGE}
          </p>
        </div>

        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <span className="flex size-8 shrink-0 overflow-hidden rounded-full border border-surface-container-high bg-surface-container-high">
              <img alt="" className="size-full object-cover" src={person.agent_archetype_avatar_path} />
            </span>
            <span className="text-label-lg font-semibold text-on-surface">{person.agent_name}</span>
          </div>
          <div className="flex flex-col gap-3 rounded-shape-lg rounded-tl-shape-xs bg-surface-container-low px-4 py-4 text-on-surface shadow-raised">
            <p className="text-body-md">{PREVIEW_AGENT_MESSAGE}</p>
            <div className="flex items-center justify-between gap-3 rounded-shape-md bg-surface-container-high p-3">
              <div>
                <div className="eyebrow-label">
                  {PREVIEW_SCHEDULE_PROPOSAL_TITLE}
                </div>
                <div className="text-body-md font-semibold text-on-surface">{PREVIEW_SCHEDULE_PROPOSAL_DETAIL}</div>
              </div>
              <span
                className={`inline-flex h-control-md shrink-0 items-center gap-2 rounded-shape-md px-4 text-label-lg font-semibold shadow-glow-sm ${PRIMARY_BUTTON_HOVERS_TO_SECONDARY_CLASS_NAME}`}
              >
                <MaterialIcon size="md" name="check" />
                Approve
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="p-4">
        <div className="flex items-end gap-2 rounded-shape-lg bg-surface-container-low p-3 shadow-floating ring-2 ring-primary-container/40">
          <span className="w-full px-1 py-2 text-body-md text-outline">Message the assistant…</span>
          <div className="flex shrink-0 items-center gap-1 pb-1">
            <span className="p-2 text-outline">
              <MaterialIcon size="md" name="mic" />
            </span>
            <span
              className={`inline-flex h-control-md items-center justify-center gap-2 rounded-shape-md px-4 text-label-lg font-semibold ${PRIMARY_BUTTON_HOVERS_TO_SECONDARY_CLASS_NAME}`}
            >
              Send
              <MaterialIcon size="md" name="arrow_upward" />
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}

// The Preview row at the bottom of the Appearance settings page: a picture of
// a plan's Overview with the session panel open and a session going, drawn with the
// same color roles and class names as the real screens. The page's color
// variables are rewritten while the person edits a swatch
// (`useAppliedThemeColors`), so the mockup repaints with them, in the light
// and the dark theme alike, and the person sees their palette on a whole
// screen before deciding.
//
// The row starts collapsed, because the mockup is tall and most visits to the
// page do not change colors. Clicking the "Preview" heading opens it. The
// open state is only kept in this component, so it is collapsed again on the
// next visit. `Collapsible` animates the height and fade with `motion` when it opens or
// closes, and removes the mockup once it has closed. The gap under the heading
// is a margin on the mockup, so it grows and shrinks with it.
//
// The mockup is only a picture. It is hidden from screen readers, and its
// buttons are plain `span` elements, so nothing in it can be focused or
// clicked. The two buttons that change to the secondary color on hover
// (Approve and Send) still do so under the pointer, because that is the one
// place the app shows that color.
export function ThemeColorsPreview() {
  const [isExpanded, setIsExpanded] = useState(false)
  return (
    <div className="flex flex-col">
      <Button
        type="button"
        aria-expanded={isExpanded}
        className="flex w-full cursor-pointer items-center gap-2 text-left"
        onClick={() => setIsExpanded((wasExpanded) => !wasExpanded)}
      >
        <MaterialIcon name={isExpanded ? "expand_more" : "chevron_right"} size="md" className="text-outline" />
        <span className="flex flex-col gap-1">
          <span className="text-body-lg text-on-surface">Preview</span>
          <span className="text-body-md text-on-surface-variant">
            Preview color changes. Hover Approve or Send to see the secondary color.
          </span>
        </span>
      </Button>
      <Collapsible isOpen={isExpanded}>
        <div
          aria-hidden="true"
          className="mt-4 flex cursor-default flex-col overflow-hidden rounded-shape-md ring-1 ring-outline-variant shadow-raised select-none page-medium:flex-row"
        >
          <PreviewSidebar />
          <PreviewPlanOverview />
          <PreviewSessionPanel />
        </div>
      </Collapsible>
    </div>
  )
}
