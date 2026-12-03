// A blurred wireframe of the sun chart and compass, drawn behind the message.
// It is decoration only, so it carries no plan data.
function SolarTelemetryWireframe() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 flex select-none flex-col justify-between overflow-hidden p-6 opacity-20 blur-2xs"
    >
      <div className="w-full">
        <div className="flex items-center justify-between border-b border-surface-container-high/40 pb-3">
          <div className="flex items-center gap-2">
            <div className="h-6 w-6 rounded-shape-xs bg-surface-container-high" />
            <div className="h-4 w-44 rounded-shape-xs bg-surface-container-high" />
          </div>
          <div className="h-4 w-28 rounded-shape-xs bg-surface-container-high/60" />
        </div>
        <svg className="mt-3 h-44 w-full" preserveAspectRatio="none" viewBox="0 0 1000 180">
          <line className="stroke-outline-variant" strokeDasharray="3 3" strokeWidth="1" x1="0" x2="1000" y1="40" y2="40" />
          <line className="stroke-outline-variant" strokeDasharray="3 3" strokeWidth="1" x1="0" x2="1000" y1="90" y2="90" />
          <line className="stroke-outline" strokeDasharray="5 4" strokeWidth="1.2" x1="0" x2="1000" y1="140" y2="140" />
          <path
            className="stroke-primary-container"
            d="M 0,20 C 260,30 450,80 650,135 C 750,155 850,170 1000,175"
            fill="none"
            strokeDasharray="6 4"
            strokeWidth="2.5"
          />
          <circle className="fill-primary-container" cx="580" cy="115" r="8" />
          <rect
            className="fill-primary-container stroke-primary-container"
            fillOpacity="0.1"
            height="150"
            strokeDasharray="4 4"
            strokeOpacity="0.3"
            width="340"
            x="420"
            y="20"
          />
        </svg>
      </div>
      <div className="layout-grid items-center border-t border-surface-container-high/40 pt-4">
        <div className="col-span-4 flex justify-center page-medium:col-span-8 page-expanded:col-span-5">
          <svg className="h-48 w-48" viewBox="0 0 200 200">
            <circle className="stroke-outline-variant" cx="100" cy="100" fill="none" r="88" strokeWidth="1.5" />
            <circle className="stroke-surface-container-highest" cx="100" cy="100" fill="none" r="64" strokeDasharray="3 3" strokeWidth="1" />
            <circle className="stroke-surface-container-highest" cx="100" cy="100" fill="none" r="40" strokeDasharray="2 3" strokeWidth="1" />
            <line className="stroke-outline-variant" strokeWidth="1" x1="100" x2="100" y1="12" y2="188" />
            <line className="stroke-outline-variant" strokeWidth="1" x1="12" x2="188" y1="100" y2="100" />
            <path className="fill-primary-container" d="M 100,100 L 25,135 A 88,88 0 0,1 18,92 Z" fillOpacity="0.25" />
            <circle className="fill-primary-container" cx="25" cy="135" r="5" />
          </svg>
        </div>
        <div className="col-span-4 space-y-3 page-medium:col-span-8 page-expanded:col-span-7">
          <div className="h-10 rounded-shape-sm border border-surface-container-high/40 bg-surface-container/60" />
          <div className="h-10 rounded-shape-sm border border-surface-container-high/40 bg-surface-container/60" />
          <div className="h-10 rounded-shape-sm border border-surface-container-high/40 bg-surface-container/60" />
        </div>
      </div>
    </div>
  )
}

// Stands in for the sun chart and compass until a location is approved. The
// real chart replaces it once the plan has a location.
export function SolarTelemetryPlaceholder() {
  return (
    <div className="relative flex min-h-45 items-center justify-center overflow-hidden rounded-shape-lg border border-surface-container-high/60 bg-surface-container-low shadow-floating">
      <SolarTelemetryWireframe />
      <div className="absolute inset-0 bg-gradient-to-b from-surface-container-lowest/85 via-surface-container-lowest/70 to-surface-container-lowest/90 backdrop-blur-md" />
      <div className="relative layer-raised mx-auto flex max-w-xl flex-col items-center px-6 py-10 text-center">
        <h2 className="mb-2 text-title-lg font-semibold tracking-tight text-on-surface">
          Light Quality &amp; Weather Unlocked with Location
        </h2>
        <p className="max-w-md text-body-lg leading-relaxed text-on-surface-variant">
          Natural light trajectories and golden hour windows will calculate automatically once a shoot location is
          approved.
        </p>
      </div>
    </div>
  )
}
