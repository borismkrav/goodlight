// Flat amber tint laid over every photo in the app so they share one look.
// Put it inside a `relative` box that also holds the photo.
export function PhotoTint() {
  return <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-primary-container/14" />
}
