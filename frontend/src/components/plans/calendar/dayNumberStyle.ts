// The look of a day number, shared by the Year, Month and Week views so a day reads
// the same everywhere. Today is a circle in the text color with its number in the page
// color, so it stands out in both the dark and the light theme. A day with at least one
// shoot is a golden circle. Today with a shoot is today's circle with a golden ring, so
// both facts stay visible. Other days are plain text. `sizeClassName` sets the circle size.
export function dayNumberClassName({
  isToday,
  hasShoots,
  sizeClassName,
}: {
  isToday: boolean
  hasShoots: boolean
  sizeClassName: string
}): string {
  const circleClassName = `inline-flex ${sizeClassName} items-center justify-center rounded-full`
  if (isToday && hasShoots) {
    return `${circleClassName} bg-on-surface font-bold text-surface-container-lowest ring-2 ring-primary-container`
  }
  if (isToday) {
    return `${circleClassName} bg-on-surface font-bold text-surface-container-lowest`
  }
  if (hasShoots) {
    return `${circleClassName} bg-primary font-semibold text-on-primary`
  }
  return "text-outline"
}
