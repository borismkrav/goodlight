import { MaterialIcon } from "../components/MaterialIcon.tsx"

const floatingCardClassName =
  "absolute layer-raised cursor-grab touch-none select-none will-change-transform active:cursor-grabbing"

export function FloatingScoutCards() {
  return (
    <>
      <h1
        data-card-id="scout-light"
        className={`${floatingCardClassName} pointer-events-auto px-4 py-2 text-display-sm font-semibold tracking-tight text-on-surface window-expanded:text-display-md`}
      >
        Scout light.
      </h1>
      <p
        data-card-id="capture-perfection"
        className={`${floatingCardClassName} pointer-events-auto bg-gradient-to-r from-primary-container via-primary-fixed-dim to-on-surface bg-clip-text px-4 py-2 text-display-sm font-semibold tracking-tight text-transparent window-expanded:text-display-md`}
      >
        Capture perfection.
      </p>

      <div
        data-card-id="perez"
        className={`${floatingCardClassName} pointer-events-auto flex items-center gap-3 rounded-shape-md border border-surface-container-high bg-surface/90 px-4 py-3 shadow-floating backdrop-blur-md transition-colors hover:border-primary-container/60`}
      >
        <span className="h-2 w-2 rounded-full bg-primary-container" />
        <div className="text-left">
          <p className="text-label-md text-on-surface">Pérez Art Museum Miami</p>
          <p className="text-body-sm text-on-surface-variant">Brutalist · Sunset · 9.8 Index</p>
        </div>
        <MaterialIcon size="sm" name="north_east" className="ml-1 text-outline" />
      </div>

      <div
        data-card-id="sun"
        className={`${floatingCardClassName} pointer-events-auto flex items-center gap-3 rounded-shape-md border border-surface-container-high bg-surface-container-lowest/90 px-4 py-2 backdrop-blur-md`}
      >
        <div className="flex h-7 w-7 items-center justify-center rounded-shape-sm border border-primary-container/20 bg-primary-container/10 text-primary-container">
          <MaterialIcon size="sm" name="sunny" />
        </div>
        <div>
          <p className="font-mono text-body-sm text-on-surface-variant uppercase">Sun Elevation</p>
          <p className="font-mono text-label-md font-semibold text-on-surface">28° · 258° WSW</p>
        </div>
      </div>

      <div
        data-card-id="brickell"
        className={`${floatingCardClassName} pointer-events-auto flex items-center gap-3 rounded-shape-md border border-surface-container-high bg-surface/90 px-4 py-2 backdrop-blur-md transition-colors hover:border-primary-container/60`}
      >
        <MaterialIcon size="sm" name="verified" className="text-tertiary" />
        <span className="text-label-md text-on-surface">Brickell Skyline Reflections</span>
        <span className="rounded-shape-xs bg-tertiary/15 px-2 py-1 font-mono text-body-sm text-tertiary">PASS #8820</span>
      </div>

      <div
        data-card-id="window"
        className={`${floatingCardClassName} pointer-events-auto flex items-center gap-2 rounded-full border border-surface-container-high bg-surface/80 px-4 py-2 text-body-sm text-on-surface-variant`}
      >
        <MaterialIcon size="xs" name="schedule" className="text-primary-container" />
        <span>
          Target Window: <strong className="font-mono text-on-surface">17:45 — 18:28</strong>
        </span>
      </div>

      <div
        data-card-id="camera"
        className={`${floatingCardClassName} pointer-events-auto flex items-center gap-3 rounded-shape-md border border-surface-container-high bg-surface/85 px-4 py-2 backdrop-blur-md`}
      >
        <MaterialIcon size="sm" name="camera" className="text-on-surface-variant" />
        <div className="text-body-sm">
          <span className="font-medium text-on-surface">Sony A7R V</span>
          <span className="text-outline"> · 24-70mm f/2.8 GM</span>
        </div>
      </div>

      <div
        data-card-id="blue-hour"
        className={`${floatingCardClassName} pointer-events-auto flex items-center gap-2 rounded-shape-sm border border-surface-container-high bg-surface-container-lowest/90 px-3 py-2 text-body-sm text-info`}
      >
        <MaterialIcon size="xs" name="nightlight" />
        <span>Blue Hour · 18:35</span>
      </div>
    </>
  )
}
