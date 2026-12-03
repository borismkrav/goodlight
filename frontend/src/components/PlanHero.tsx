import { useRef, useState, type ChangeEvent } from "react"
import { ACCEPTED_IMAGE_TYPES } from "../api/imageUploadLimits.ts"
import type { PhotoDisplayMode, Plan, PlanListItem } from "../api/types.ts"
import { OptionsMenuButton } from "./OptionsMenuButton.tsx"
import { PhotoPlaceholder } from "./PhotoPlaceholder.tsx"
import { PhotoTint } from "./PhotoTint.tsx"

// The photo the hero shows for the plan's stored choice. "Show location" falls
// back to the city photo while the chosen place has none, and "Custom image"
// does the same while the person has uploaded no picture. "Use default image"
// has no photo on purpose. Null means no photo is shown, and the hero draws the
// placeholder instead.
export function heroPhotoUrlFor(plan: PlanListItem): string | null {
  if (plan.photo_display_mode === "default") {
    return null
  }
  if (plan.photo_display_mode === "custom") {
    return plan.custom_image_url ?? plan.city_photo_url
  }
  if (plan.photo_display_mode === "location") {
    return plan.place_photo_url ?? plan.city_photo_url
  }
  return plan.city_photo_url
}

const heroPhotoAltTextByMode: Record<PhotoDisplayMode, string> = {
  city: "The city",
  location: "The chosen location",
  custom: "The custom hero image",
  default: "The default placeholder image",
}

type PlanHeroProps = {
  plan: Plan
  onChangePhotoDisplayMode: (photoDisplayMode: PhotoDisplayMode) => void
  // Upload the picked file as the hero image. Resolves when the change is done,
  // whether it worked or not, so the hero can show that it is busy. The page
  // shows the sentence for a failure.
  onUploadCustomImage: (imageFile: File) => Promise<void>
}

// The photo at the top of the Overview tab, with the ellipsis menu that switches
// it between the city, the chosen location, the person's own image, and the
// default placeholder. The photo fills the box its parent gives it, so the
// parent decides the width and the corners. It is positioned absolutely and
// cropped with `object-cover`, so its own size never changes the banner's size.
// "Custom image" always opens the file picker, so choosing it again is how the
// person replaces the picture.
export function PlanHero({ plan, onChangePhotoDisplayMode, onUploadCustomImage }: PlanHeroProps) {
  const heroPhotoUrl = heroPhotoUrlFor(plan)
  // A photo URL that failed to load is remembered so the placeholder shows
  // instead of a broken image. A different URL gets a fresh try.
  const [failedPhotoUrl, setFailedPhotoUrl] = useState<string | null>(null)
  const shownPhotoUrl = heroPhotoUrl !== null && heroPhotoUrl !== failedPhotoUrl ? heroPhotoUrl : null
  const placePhotoIsAvailable = plan.place_photo_url !== null
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [isChangingImage, setIsChangingImage] = useState(false)
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  async function uploadPickedFile(changeEvent: ChangeEvent<HTMLInputElement>) {
    const pickedFile = changeEvent.target.files?.[0]
    // Clearing the input lets the person pick the same file again after a failure.
    changeEvent.target.value = ""
    if (pickedFile === undefined) {
      return
    }
    setIsChangingImage(true)
    await onUploadCustomImage(pickedFile)
    setIsChangingImage(false)
  }

  return (
    <div className="group relative h-full overflow-hidden bg-surface-container-low">
      <div className="relative h-full min-h-56 w-full overflow-hidden page-medium:min-h-80">
        {shownPhotoUrl !== null ? (
          <img
            alt={heroPhotoAltTextByMode[plan.photo_display_mode]}
            className={`absolute inset-0 h-full w-full object-cover object-center transition-[transform,opacity] duration-long ease-standard group-hover:scale-[1.02] ${isChangingImage ? "opacity-50" : ""}`}
            src={shownPhotoUrl}
            onError={() => setFailedPhotoUrl(shownPhotoUrl)}
          />
        ) : (
          <PhotoPlaceholder />
        )}
        {shownPhotoUrl !== null ? <PhotoTint /> : null}
        <div className="absolute inset-0 bg-gradient-to-t from-surface-container-lowest via-surface-container-lowest/60 to-transparent" />
        <div className="absolute inset-0 bg-gradient-to-r from-surface-container-lowest/80 via-transparent to-surface-container-lowest/40" />
        <div className="absolute top-4 right-4 layer-raised inline-flex items-center rounded-full border border-surface-container-high/60 bg-surface-container-lowest/80 p-1 shadow-floating backdrop-blur-xl">
          <OptionsMenuButton
            isOpen={isMenuOpen}
            placement="floating"
            menuItems={[
              {
                label: "Show city",
                iconName: "location_city",
                isSelected: plan.photo_display_mode === "city",
                onSelect: () => onChangePhotoDisplayMode("city"),
              },
              {
                label: "Show location",
                iconName: "pin_drop",
                isSelected: plan.photo_display_mode === "location",
                isDisabled: !placePhotoIsAvailable,
                disabledReason: "Available once a location is chosen",
                onSelect: () => onChangePhotoDisplayMode("location"),
              },
              {
                label: "Custom image",
                iconName: "image",
                isSelected: plan.photo_display_mode === "custom",
                isDisabled: isChangingImage,
                onSelect: () => fileInputRef.current?.click(),
              },
              {
                label: "Use default image",
                iconName: "photo_camera",
                isSelected: plan.photo_display_mode === "default",
                onSelect: () => onChangePhotoDisplayMode("default"),
              },
            ]}
            onToggle={() => setIsMenuOpen((wasOpen) => !wasOpen)}
            onClose={() => setIsMenuOpen(false)}
          />
          <input
            ref={fileInputRef}
            type="file"
            accept={ACCEPTED_IMAGE_TYPES}
            className="hidden"
            tabIndex={-1}
            aria-hidden="true"
            onChange={(changeEvent) => void uploadPickedFile(changeEvent)}
          />
        </div>
      </div>
    </div>
  )
}
