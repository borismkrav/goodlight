import { Button } from "./Button.tsx"

type ToggleSwitchProps = {
  isOn: boolean
  label: string
  isDisabled?: boolean
  onToggle: (nextIsOn: boolean) => void
}

// An on/off switch, such as "Ripple shots" on the Day tab. It is a `<button role="switch">`, so a screen reader announces it
// as a switch with its state, and Space and Enter flip it like a click.
// `label` names what the switch controls for assistive technology; the
// visible text next to it belongs to the caller. The knob slides with a
// transform, so the motion stays smooth, and `motion-reduce` turns the slide
// off for people who asked their system for less motion.
export function ToggleSwitch({ isOn, label, isDisabled = false, onToggle }: ToggleSwitchProps) {
  const trackClassName = isOn ? "bg-primary-container" : "bg-surface-container-highest"
  const knobPositionClassName = isOn ? "translate-x-5" : "translate-x-0"
  return (
    <Button
      type="button"
      role="switch"
      aria-checked={isOn}
      aria-label={label}
      disabled={isDisabled}
      onClick={() => onToggle(!isOn)}
      className={`relative h-6 w-11 shrink-0 cursor-pointer rounded-full p-1 transition-colors duration-medium focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-60 motion-reduce:transition-none ${trackClassName}`}
    >
      <span
        aria-hidden="true"
        className={`block h-4 w-4 rounded-full bg-surface-container-lowest shadow-raised transition-transform duration-medium motion-reduce:transition-none ${knobPositionClassName}`}
      />
    </Button>
  )
}
