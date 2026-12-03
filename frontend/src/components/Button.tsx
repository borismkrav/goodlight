import type { ComponentPropsWithRef } from "react"

// Hover behavior every button shares: while the pointer is over an enabled
// button, each icon inside it grows to 110% and shrinks back when the pointer
// leaves.
//
// The selector finds `.material-symbols-outlined`, the glyph span that
// `MaterialIcon` renders, anywhere inside the button. So the effect works
// whether the icon sits before the label, after it, or inside a wrapper such as
// a tooltip, and the caller does not have to add any class to the icon.
// It scales the glyph span and not the outer span that receives the caller's
// className, so an icon that already has `transition-colors` keeps its color
// fade. `enabled:` leaves a disabled button's icon still, because growing would
// suggest the button can be pressed.
//
// Tailwind only generates classes it finds written out in full in the source,
// so the selector is a literal here and not built from a constant.
const ICON_HOVER_SCALE_CLASS_NAME =
  "[&_.material-symbols-outlined]:transition-transform enabled:hover:[&_.material-symbols-outlined]:scale-110"

// On a touch screen, a button gets an invisible 48px area around it, so a small
// icon button can still be tapped with a finger. The rule is `.touch-target` in
// `index.css`; it does nothing for a mouse, so buttons look the same on desktop.
const TOUCH_TARGET_CLASS_NAME = "touch-target"

type ButtonProps = ComponentPropsWithRef<"button">

// The one `<button>` element the app renders. Every clickable button uses it,
// so the icon hover behavior above is the same everywhere and is changed in
// one place, and so is the 48px touch area on a touch screen. Look and layout
// stay with the caller through `className`, and every other prop goes straight
// to the `<button>`.
//
// Extra effects that only one button has, such as the light sweep around
// Scout Locations, wrap this component from the outside (`MetallicSweepBorder`)
// and are not part of it.
export function Button({ className, ...buttonProps }: ButtonProps) {
  const buttonClassName = [ICON_HOVER_SCALE_CLASS_NAME, TOUCH_TARGET_CLASS_NAME, className]
    .filter(Boolean)
    .join(" ")

  // oxlint-disable-next-line react/forbid-elements -- the one allowed <button>
  return <button className={buttonClassName} {...buttonProps} />
}
