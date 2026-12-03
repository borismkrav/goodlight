import { locationThumbnailClassName } from "./LocationOptionCardView.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

type PhotoPlaceholderProps = {
  // The icon's size. The plan hero is large, and a shot card's picture is small.
  iconSize?: "sm" | "md" | "lg" | "xl"
}

// What is drawn where a picture would be and there is none: the app's gradient
// with a camera icon in the middle. The plan hero and the shot cards both show
// it, so "no picture yet" looks the same wherever it appears. It fills the box
// it is put in, and it is hidden from screen readers because it only marks an
// empty place.
export function PhotoPlaceholder({ iconSize = "xl" }: PhotoPlaceholderProps) {
  return (
    <div aria-hidden="true" className={`flex h-full w-full items-center justify-center ${locationThumbnailClassName(1)}`}>
      <MaterialIcon size={iconSize} name="photo_camera" className="text-on-photo/40" />
    </div>
  )
}
