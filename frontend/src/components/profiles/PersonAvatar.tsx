import type { Person } from "../../api/types.ts"
import { initialsOf } from "./profileLabels.ts"

type PersonAvatarSize = "small" | "medium" | "large"

const avatarSizeClassNames: Record<PersonAvatarSize, string> = {
  small: "h-8 w-8 text-label-md",
  medium: "h-16 w-16 text-title-lg font-semibold",
  large: "h-20 w-20 text-headline-md font-semibold tracking-tighter",
}

type PersonAvatarProps = {
  person: Person
  // "small" for the sidebar and session turns, "medium" for the home page's profile
  // picker, "large" for the settings page.
  size?: PersonAvatarSize
  // Extra classes for the circle, such as the profile picker's hover border.
  // Use a variant class (`group-hover:`) to change a color: a plain color
  // class would conflict with the defaults below, and Tailwind does not
  // promise which of two plain classes wins.
  className?: string
}

// The round avatar for a person: their profile photo when `photo_url` is set,
// and their initials when it is null. The sidebar profile menu, the user
// turns in the session, the settings pages, and the home page's profile picker
// all render this component, so a new photo shows in every place at once.
// The browser caches the image by its URL, so twenty session turns load it once.
export function PersonAvatar({ person, size = "small", className = "" }: PersonAvatarProps) {
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center overflow-hidden rounded-full border border-surface-container-high bg-surface-container-high text-on-surface ${avatarSizeClassNames[size]} ${className}`}
    >
      {person.photo_url === null ? (
        initialsOf(person)
      ) : (
        <img src={person.photo_url} alt="" className="h-full w-full object-cover" />
      )}
    </span>
  )
}
