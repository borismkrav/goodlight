import type { ReactNode } from "react"
import Skeleton from "react-loading-skeleton"
import { formatPlaceArea } from "../api/shootScheduleLabel.ts"
import type { LocationOptionCard } from "../api/types.ts"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { PhotoTint } from "./PhotoTint.tsx"
import { Button } from "./Button.tsx"

const locationThumbnailClassNames = [
  "bg-gradient-to-br from-primary/80 to-thumbnail-plum",
  "bg-gradient-to-br from-thumbnail-teal to-surface-container-lowest",
  "bg-gradient-to-br from-thumbnail-rose to-surface",
]

// The photo area has a fixed height, not a 16:10 ratio. With a ratio the photo
// grows with the card, so widening the session made each card taller and pushed
// the buttons down the screen.
export const LOCATION_HERO_HEIGHT_CLASS_NAME = "h-24"

type LocationOptionCardViewProps =
  | {
      cardState: "loading"
      position: number
    }
  | {
      cardState: "ready"
      locationOption: LocationOptionCard
      isBusy: boolean
      // True when the session is read-only: the card is shown without Approve and Reject.
      isReadOnly: boolean
      // True when the card can no longer be used: this session approved a card, or the card
      // was found for a city or landmark the plan no longer has. It is shown dimmed.
      isFinished: boolean
      onApprove: (locationOptionId: string) => void
      onReject: (locationOptionId: string) => void
    }

export function locationThumbnailClassName(position: number): string {
  return locationThumbnailClassNames[(position - 1) % locationThumbnailClassNames.length]
}

export function LocationOptionCardView(props: LocationOptionCardViewProps) {
  switch (props.cardState) {
    case "loading":
      return <LocationOptionCardSkeleton position={props.position} />
    case "ready":
      return (
        <LocationOptionReadyCard
          locationOption={props.locationOption}
          isBusy={props.isBusy}
          isReadOnly={props.isReadOnly}
          isFinished={props.isFinished}
          onApprove={props.onApprove}
          onReject={props.onReject}
        />
      )
    default: {
      const unexpectedCardState: never = props
      return unexpectedCardState
    }
  }
}

function LocationOptionCardFrame({ children, isDimmed = false }: { children: ReactNode; isDimmed?: boolean }) {
  return (
    <div
      className={`flex h-full flex-col overflow-hidden rounded-shape-md border border-surface-container-high bg-surface-container transition-opacity ${
        isDimmed ? "opacity-45" : ""
      }`}
    >
      {children}
    </div>
  )
}

function LocationOptionCardSkeleton({ position }: { position: number }) {
  return (
    <LocationOptionCardFrame>
      <div className="flex h-full flex-1 flex-col" aria-label={`Loading location option ${position}`}>
        <div className={`relative shrink-0 ${LOCATION_HERO_HEIGHT_CLASS_NAME}`}>
          <Skeleton
            height="100%"
            borderRadius={0}
            inline
            containerClassName="absolute inset-0 block leading-none"
          />
          <Skeleton
            width={96}
            height={20}
            borderRadius={999}
            inline
            containerClassName="absolute top-2 right-2 block leading-none"
          />
        </div>
        <div className="flex-1 px-3 py-3">
          <Skeleton height={22} width="66%" inline containerClassName="block leading-none" />
          <div className="mt-3 flex flex-col gap-2">
            <Skeleton height={18} inline containerClassName="block leading-none" />
            <Skeleton height={18} width="91%" inline containerClassName="block leading-none" />
            <Skeleton height={18} width="80%" inline containerClassName="block leading-none" />
          </div>
        </div>
        <div className="mt-auto flex shrink-0 items-center justify-end gap-1 border-t border-surface-container-high px-3 py-2">
          <Skeleton
            width={32}
            height={32}
            borderRadius={8}
            inline
            containerClassName="block leading-none"
          />
          <Skeleton
            width={32}
            height={32}
            borderRadius={8}
            inline
            containerClassName="block leading-none"
          />
        </div>
      </div>
    </LocationOptionCardFrame>
  )
}

function LocationOptionReadyCard({
  locationOption,
  isBusy,
  isReadOnly,
  isFinished,
  onApprove,
  onReject,
}: {
  locationOption: LocationOptionCard
  isBusy: boolean
  isReadOnly: boolean
  isFinished: boolean
  onApprove: (locationOptionId: string) => void
  onReject: (locationOptionId: string) => void
}) {
  const thumbnailClassName = locationThumbnailClassName(locationOption.position)
  const isApprovedHere = locationOption.selection_status === "approved"
  // The approved card keeps its full brightness, so the session still shows what was chosen.
  const isDimmed = isFinished && !isApprovedHere
  const placeArea = formatPlaceArea(locationOption, locationOption.location_option_name)
  return (
    <LocationOptionCardFrame isDimmed={isDimmed}>
      <div className="relative shrink-0">
        {locationOption.photo_url ? (
          <>
            <img
              alt=""
              src={locationOption.photo_url}
              className={`${LOCATION_HERO_HEIGHT_CLASS_NAME} w-full object-cover`}
            />
            <PhotoTint />
          </>
        ) : (
          <div className={`flex ${LOCATION_HERO_HEIGHT_CLASS_NAME} items-end p-3 ${thumbnailClassName}`}>
            <MaterialIcon size="md" name="photo_camera" className="text-on-photo/80" />
          </div>
        )}
        {locationOption.label ? (
          <span className="absolute top-2 right-2 rounded-full bg-primary px-2 py-1 text-label-md text-on-primary">
            {locationOption.label}
          </span>
        ) : null}
      </div>
      <div className="flex-1 px-3 py-3">
        <h3 className="text-title-md font-semibold text-on-surface">
          {locationOption.location_option_name}
        </h3>
        {placeArea ? (
          <p className="mt-1 flex items-center gap-1 text-body-md text-on-surface-variant">
            <MaterialIcon size="sm" name="location_on" />
            <span>{placeArea}</span>
          </p>
        ) : null}
        <ul className="mt-2 list-disc space-y-1 pl-4 text-body-sm text-on-surface-variant">
          {locationOption.match_bullets.map((bullet) => (
            <li key={bullet}>{bullet}</li>
          ))}
        </ul>
      </div>
      {isApprovedHere ? (
        <div className="mt-auto flex shrink-0 items-center justify-end gap-2 border-t border-surface-container-high px-4 py-3 text-label-lg text-primary">
          <MaterialIcon size="md" name="check_circle" />
          <span>Approved</span>
        </div>
      ) : isReadOnly ? null : (
        <div className="mt-auto flex shrink-0 items-center justify-end gap-1 border-t border-surface-container-high px-3 py-2">
          <HoverTooltip label="Reject">
            <Button
              type="button"
              aria-label={`Reject ${locationOption.location_option_name ?? "location"}`}
              disabled={isBusy || isFinished}
              className="rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:opacity-50"
              onClick={() => onReject(locationOption.location_option_id)}
            >
              <MaterialIcon size="md" name="close" />
            </Button>
          </HoverTooltip>
          <HoverTooltip label="Approve">
            <Button
              type="button"
              aria-label={`Approve ${locationOption.location_option_name ?? "location"}`}
              disabled={isBusy || isFinished}
              className="rounded-shape-sm p-2 text-primary transition-colors hover:bg-primary/10 disabled:opacity-50"
              onClick={() => onApprove(locationOption.location_option_id)}
            >
              <MaterialIcon size="md" name="check" />
            </Button>
          </HoverTooltip>
        </div>
      )}
    </LocationOptionCardFrame>
  )
}
