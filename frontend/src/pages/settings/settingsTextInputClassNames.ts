// The look of a text field on the settings pages: a rounded box that lightens
// and shows an amber ring while the field inside has focus. The profile fields,
// the contact editor and the plan forms share these, so every text field
// looks the same.
//
// The height and background are options rather than part of a fixed string. A
// second `h-*` or `bg-*` class added after the string does not win: Tailwind
// applies whichever class comes later in its own stylesheet, not the one
// written last. A field that sits in a shorter row, or on a card of the same
// color, passes its own value here instead.
export function textInputBoxClassName({
  heightClassName = "h-control-md",
  backgroundClassName = "bg-surface-container",
}: {
  heightClassName?: string
  backgroundClassName?: string
} = {}): string {
  return `flex ${heightClassName} items-center rounded-shape-sm ${backgroundClassName} px-4 transition-all focus-within:bg-surface-container-high focus-within:ring-2 focus-within:ring-primary-container/35`
}

export const TEXT_INPUT_CLASS_NAME =
  "w-full bg-transparent text-body-lg text-on-surface placeholder:text-outline focus:outline-none"
