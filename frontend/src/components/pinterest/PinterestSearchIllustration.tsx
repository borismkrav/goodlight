// The picture above the Pinterest tab's first message: two photos fanned out behind a
// magnifying glass that frames a small landscape (a sun over a hill). It tells the
// person at a glance that this tab searches for pictures. It is decoration only, so it
// is hidden from screen readers; the sentence under it says the same thing in words.
// Colors come from theme tokens, so the picture follows the light and dark themes.
export function PinterestSearchIllustration() {
  return (
    // design-scale-ignore: the SVG drawing units are the artwork's own coordinates, not page sizes.
    <svg aria-hidden="true" viewBox="0 0 120 120" fill="none" className="size-32 shrink-0">
      {/* The photo at the back, tilted left. */}
      <g transform="rotate(-10 40 46)">
        <rect x="14" y="20" width="52" height="52" rx="8" className="fill-surface-container stroke-outline-variant" strokeWidth="2" />
        <circle cx="30" cy="36" r="5" className="fill-outline-variant" />
        <path d="M14 62 L32 46 L48 60 L56 54 L66 64 V64 A8 8 0 0 1 58 72 H22 A8 8 0 0 1 14 64 Z" className="fill-outline-variant/60" />
      </g>

      {/* The photo in front, tilted right. */}
      <g transform="rotate(8 70 42)">
        <rect x="42" y="12" width="56" height="56" rx="8" className="fill-primary-container/15 stroke-primary-container" strokeWidth="2" />
        <circle cx="60" cy="30" r="6" className="fill-primary-container" />
        <path d="M42 58 L62 40 L78 54 L86 48 L98 60 V60 A8 8 0 0 1 90 68 H50 A8 8 0 0 1 42 60 Z" className="fill-primary-container/40" />
      </g>

      {/* The magnifying glass: a lens that frames a small landscape, and its handle. */}
      <circle cx="72" cy="70" r="24" className="fill-surface stroke-primary" strokeWidth="5" />
      <circle cx="72" cy="70" r="24" className="fill-primary/10" />
      <circle cx="64" cy="62" r="4" className="fill-primary" />
      <path d="M52 86 L66 72 L76 82 L82 76 L92 86 A24 24 0 0 1 52 86 Z" className="fill-primary/60" />
      <line x1="90" y1="88" x2="108" y2="106" className="stroke-primary" strokeWidth="8" strokeLinecap="round" />

      {/* A sparkle where the lens catches the light. */}
      <path d="M100 14 L103 22 L111 25 L103 28 L100 36 L97 28 L89 25 L97 22 Z" className="fill-tertiary" />
      <path d="M16 90 L17.5 94 L21.5 95.5 L17.5 97 L16 101 L14.5 97 L10.5 95.5 L14.5 94 Z" className="fill-secondary" />
    </svg>
  )
}
