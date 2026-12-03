import { MaterialIcon } from "../MaterialIcon.tsx"

// A preview at the bottom of the Gear page of the kinds of gear the app will
// track next. It is fixed product copy, not data: the app has no lights,
// modifiers, or grip yet, so nothing here can be pressed.

const UPCOMING_GEAR_CATEGORIES = [
  {
    iconName: "wb_incandescent",
    title: "Continuous lights",
    description: "LED panels, COB lights, and tubes, with their mounts and power.",
  },
  {
    iconName: "flare",
    title: "Softboxes & modifiers",
    description: "Softboxes, domes, lanterns, and silks, matched to the lights they fit.",
  },
  {
    iconName: "hardware",
    title: "Grips & rigging",
    description: "C-stands, arms, clamps, and sandbags for building a set.",
  },
]

export function UpcomingGearCategories() {
  return (
    <details className="group overflow-hidden rounded-shape-md border border-surface-container-high bg-surface-container-low/60" open>
      <summary className="flex cursor-pointer items-center justify-between p-4 select-none transition-colors hover:bg-surface-container-low">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-shape-sm bg-surface-container text-outline group-open:text-primary">
            <MaterialIcon size="md" name="lightbulb" />
          </div>
          <div>
            <h3 className="text-body-lg font-semibold text-on-surface">Coming soon: lighting and grip</h3>
            <p className="text-label-md text-outline">Lights, modifiers, and stands will live here too.</p>
          </div>
        </div>
        <MaterialIcon size="md" name="expand_more" className="text-outline transition-transform group-open:rotate-180" />
      </summary>
      <div className="layout-grid border-t border-surface-container-high/60 p-4 *:col-span-4 page-medium:*:col-span-8 page-expanded:*:col-span-4">
        {UPCOMING_GEAR_CATEGORIES.map((upcomingCategory) => (
          <div
            key={upcomingCategory.title}
            className="flex flex-col justify-between rounded-shape-sm border border-dashed border-surface-container-high bg-surface-container-lowest p-4"
          >
            <div className="flex items-center gap-2 text-on-surface">
              <MaterialIcon size="md" name={upcomingCategory.iconName} className="text-outline" />
              <span className="text-body-md font-medium">{upcomingCategory.title}</span>
            </div>
            <p className="mt-2 text-label-md text-outline">{upcomingCategory.description}</p>
            <span className="mt-3 inline-flex w-fit items-center rounded-full bg-surface-container px-2 py-1 text-label-md text-outline">
              Coming soon
            </span>
          </div>
        ))}
      </div>
    </details>
  )
}
