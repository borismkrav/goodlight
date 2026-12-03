import type { LocationOptionCard } from "../api/types.ts"
import { HoverTooltip } from "./HoverTooltip.tsx"
import {
  LOCATION_HERO_HEIGHT_CLASS_NAME,
  LocationOptionCardView,
  locationThumbnailClassName,
} from "./LocationOptionCardView.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

// Matches `CITY_SLOT_COUNT` in backend/plan/plan_location_service.py: a search
// fills three cards in the plan's city. A plan that names a landmark is never
// scouted, so every set of cards has this many slots.
const CITY_SLOT_COUNT = 3

export function LocationOptionsPanel({
  locationOptions,
  locationSearchInProgress,
  replacingLocationOptionId,
  isBusy,
  isReadOnly,
  isCompact = false,
  onApprove,
  onReject,
  onRetry,
}: {
  locationOptions: LocationOptionCard[]
  locationSearchInProgress: boolean
  replacingLocationOptionId: string | null
  isBusy: boolean
  // True when the open session is read-only, so the cards cannot be approved or rejected.
  isReadOnly: boolean
  // True in the session drawer: no indent for an avatar. The three cards share
  // one row once the panel is 28rem wide, whatever the drawer's width.
  isCompact?: boolean
  onApprove: (locationOptionId: string) => void
  onReject: (locationOptionId: string) => void
  onRetry: () => void
}) {
  if (locationOptions.length === 0 && !locationSearchInProgress) {
    return null
  }
  const cardsByPosition = new Map(locationOptions.map((card) => [card.position, card]))
  const highestPosition = Math.max(CITY_SLOT_COUNT, ...locationOptions.map((card) => card.position))
  const displayPositions = Array.from({ length: highestPosition }, (_, index) => index + 1)
  const readyCount = locationOptions.filter((card) => card.card_state === "ready").length
  // Once a card is approved in this session, the session's cards are finished.
  const sessionHasApprovedCard = locationOptions.some((card) => card.selection_status === "approved")
  const showReplayOnUnresolved = !locationSearchInProgress

  return (
    <div className={`@container flex flex-col gap-4 ${isCompact ? "" : "ml-11"}`}>
      <div>
        <h2 className="text-label-lg font-semibold tracking-wide text-on-surface uppercase">
          Recommended Location Options
        </h2>
        <p className="mt-1 text-body-md text-outline">
          {readyCount} Options
        </p>
      </div>
      <div className="grid grid-cols-1 items-stretch gap-3 @md:grid-cols-3">
        {displayPositions.map((position) => {
          const locationOption = cardsByPosition.get(position)
          if (!locationOption && locationSearchInProgress) {
            return (
              <LocationOptionCardView
                key={`loading-${position}`}
                cardState="loading"
                position={position}
              />
            )
          }
          if (!locationOption) {
            return null
          }
          if (locationOption.location_option_id === replacingLocationOptionId) {
            return (
              <LocationOptionCardView
                key={`replacing-${position}`}
                cardState="loading"
                position={position}
              />
            )
          }
          if (locationOption.card_state === "unresolved") {
            return (
              <LocationUnresolvedCard
                key={locationOption.location_option_id}
                position={locationOption.position}
                showReplay={showReplayOnUnresolved}
                isBusy={isBusy}
                onRetry={onRetry}
              />
            )
          }
          return (
            <LocationOptionCardView
              key={locationOption.location_option_id}
              cardState="ready"
              locationOption={locationOption}
              isBusy={isBusy}
              isReadOnly={isReadOnly}
              isFinished={sessionHasApprovedCard || locationOption.is_outdated}
              onApprove={onApprove}
              onReject={onReject}
            />
          )
        })}
      </div>
    </div>
  )
}

function LocationUnresolvedCard({
  position,
  showReplay,
  isBusy,
  onRetry,
}: {
  position: number
  showReplay: boolean
  isBusy: boolean
  onRetry: () => void
}) {
  const thumbnailClassName = locationThumbnailClassName(position)
  return (
    <div className="flex h-full flex-col overflow-hidden rounded-shape-md border border-surface-container-high bg-surface-container">
      <div
        className={`relative flex ${LOCATION_HERO_HEIGHT_CLASS_NAME} shrink-0 items-center justify-center ${thumbnailClassName}`}
      >
        {showReplay ? (
          <HoverTooltip label="Search for matching places again">
            <Button
              type="button"
              aria-label="Retry location search"
              disabled={isBusy}
              className="flex size-control-lg items-center justify-center rounded-full bg-surface-container-lowest/80 text-primary transition-colors hover:bg-surface-container-lowest disabled:opacity-50"
              onClick={onRetry}
            >
              <MaterialIcon size="lg" name="replay" />
            </Button>
          </HoverTooltip>
        ) : (
          <MaterialIcon size="lg" name="photo_camera" className="text-on-photo/70" />
        )}
      </div>
      <div className="flex-1 px-3 py-3">
        <p className="text-body-md text-outline">No matching place yet</p>
      </div>
    </div>
  )
}
