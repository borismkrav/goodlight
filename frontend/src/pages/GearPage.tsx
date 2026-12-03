import { useState, type ReactNode } from "react"
import { errorText } from "../api/apiClient.ts"
import { getGearUsage, setGearArchived, setGearDefault } from "../api/gearClient.ts"
import type { GearInventory, OwnedCamera, OwnedGearUsage, OwnedLens, OwnedMountAdapter } from "../api/types.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { ErrorMessage } from "../components/ErrorMessage.tsx"
import { ArchiveGearItemDialog } from "../components/gear/ArchiveGearItemDialog.tsx"
import { GearCaseIllustration } from "../components/gear/GearCaseIllustration.tsx"
import {
  CameraCard,
  LensCard,
  MountAdapterCard,
  type GearItemMenuControls,
  type LensFitForSelectedCamera,
} from "../components/gear/GearItemCards.tsx"
import { mountAdapterNameOf } from "../components/gear/gearLabels.ts"
import { UpcomingGearCategories } from "../components/gear/UpcomingGearCategories.tsx"
import { MaterialIcon } from "../components/MaterialIcon.tsx"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "../components/pageWidth.ts"
import { showArchivedButtonClassName } from "../components/plans/planListParts.tsx"
import { CountChip } from "../components/CountChip.tsx"
import { SearchInput } from "../components/SearchInput.tsx"
import { notifyGearChanged } from "../gearChanges.ts"
import { gearInventoryStore } from "../gearInventoryStore.ts"
import { countOwnedGearItems } from "../hooks/useGearItemCount.ts"
import { useSharedResource } from "../hooks/useSharedResource.ts"
import { namePartsMatchSearchText } from "../searchText.ts"
import { Button } from "../components/Button.tsx"

// The Gear page: every camera body, lens, and mount adapter the person owns,
// from `GET /api/gear/inventory`. Pressing a body selects it, and each lens
// then says whether it fits that body natively, through an owned adapter, or
// not at all. The fits come from the API, so the page never repeats the mount
// rule. Until a body is selected, no lens is dimmed for not fitting. Add Item
// opens a session in the session panel, because gear is added by naming it to Claude.

// Every section lays its cards out as small tiles in this grid. The columns
// follow the width of the page area, not of the window, because the session panel
// beside the page takes a changing share of the window. The tiles take a third
// of the row (4 of 12 columns) and a quarter on a large page (3 of 12): that is
// 1 tile per row on a phone, 2 on a tablet, 3 on a laptop and 4 on a wide
// screen. A tile holds an icon, a name and a footer, so it is never narrower
// than about 170px.
const GEAR_CARD_GRID_CLASS_NAME = "layout-grid *:col-span-4 page-large:*:col-span-3"

const ADD_ITEM_BUTTON_CLASS_NAME =
  "flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 text-label-lg font-semibold text-on-primary-container shadow-glow-sm transition-all hover:bg-primary"

// The archive toggle and the search box decide which items show. The search
// matches the item's maker and model.
function isItemShown(
  item: { is_archived: boolean; maker: string | null; model: string | null },
  showArchivedGear: boolean,
  searchText: string,
): boolean {
  if (item.is_archived && !showArchivedGear) {
    return false
  }
  return namePartsMatchSearchText(searchText, [item.maker, item.model])
}

// How one lens fits the selected body, read from the fits the API returned.
// An archived lens counts as not owned, so it says nothing about fitting.
function lensFitForCamera(
  inventory: GearInventory,
  lens: OwnedLens,
  selectedCamera: OwnedCamera | null,
): LensFitForSelectedCamera {
  if (selectedCamera === null || lens.is_archived) {
    return { kind: "none" }
  }
  const cameraLensFit = inventory.camera_lens_fits.find(
    (fit) => fit.camera_item_id === selectedCamera.item_id && fit.lens_item_id === lens.item_id,
  )
  if (cameraLensFit === undefined) {
    return { kind: "incompatible", cameraName: selectedCamera.model }
  }
  if (cameraLensFit.mount_adapter_item_ids.length === 0) {
    return { kind: "native", mountName: selectedCamera.mount_name }
  }
  const mountAdapterNames = cameraLensFit.mount_adapter_item_ids
    .map((mountAdapterItemId) =>
      inventory.mount_adapters.find((mountAdapter) => mountAdapter.item_id === mountAdapterItemId),
    )
    .filter((mountAdapter): mountAdapter is OwnedMountAdapter => mountAdapter !== undefined)
    .map(mountAdapterNameOf)
  return { kind: "adapted", mountAdapterNames }
}

// One gear category: its icon, title, and a chip with how many items it shows.
// `fitCountLabel` adds a second, highlighted chip, which the Lenses section uses
// to say how many lenses fit the selected camera body.
function GearSection({
  iconName,
  title,
  shownItemCount,
  fitCountLabel,
  hint,
  children,
}: {
  iconName: string
  title: string
  shownItemCount: number
  fitCountLabel?: string
  hint?: string
  children: ReactNode
}) {
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <MaterialIcon size="md" name={iconName} className="text-primary" />
          <h2 className="text-title-lg font-semibold tracking-tight text-on-surface">{title}</h2>
          <CountChip label={shownItemCount} />
          {fitCountLabel === undefined ? null : <CountChip label={fitCountLabel} isHighlighted />}
        </div>
        {hint === undefined ? null : (
          <span className="font-mono eyebrow-label">{hint}</span>
        )}
      </div>
      {children}
    </section>
  )
}

function EmptySectionNotice({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-shape-md border border-dashed border-surface-container-high bg-surface-container/40 px-4 py-6 text-center text-body-md text-outline">
      {children}
    </p>
  )
}

// An item the person asked to archive, waiting for their answer in the dialog.
type PendingArchive = {
  itemId: string
  // The plans and shots that use the item, or null when that could not be read.
  gearUsage: OwnedGearUsage | null
}

export function GearPage() {
  const { startAddingGear } = useSessionPanel()
  // The inventory is shared with the left nav's gear count and loads once, so
  // opening this page does not request it a second time.
  const { data: inventory, loadError } = useSharedResource(gearInventoryStore)
  const loadErrorMessage = loadError === null ? null : errorText(loadError, "Your gear could not be loaded.")
  const [selectedCameraItemId, setSelectedCameraItemId] = useState<string | null>(null)
  const [showArchivedGear, setShowArchivedGear] = useState(false)
  const [searchText, setSearchText] = useState("")
  const [openMenuItemId, setOpenMenuItemId] = useState<string | null>(null)
  const [changingItemId, setChangingItemId] = useState<string | null>(null)
  const [changeErrorMessage, setChangeErrorMessage] = useState<string | null>(null)
  const [pendingArchive, setPendingArchive] = useState<PendingArchive | null>(null)

  function retryLoadInventory() {
    gearInventoryStore.reload()
  }

  // Runs one menu action. The reply is the whole inventory, which goes to the
  // shared inventory store, so this page and the left nav's count show it
  // without loading it again.
  async function changeGearItem(itemId: string, changeRequest: () => Promise<GearInventory>, fallbackMessage: string) {
    setChangingItemId(itemId)
    setChangeErrorMessage(null)
    try {
      notifyGearChanged(await changeRequest())
    } catch (error: unknown) {
      setChangeErrorMessage(errorText(error, fallbackMessage))
    } finally {
      setChangingItemId(null)
    }
  }

  // Archives the item at once when no plan uses it, and asks first when one does
  // (or when that could not be read), because archiving also removes the item from
  // the kit list of those plans and from the shots that planned it.
  async function requestArchive(itemId: string) {
    let gearUsage: OwnedGearUsage | null
    try {
      gearUsage = await getGearUsage(itemId)
    } catch {
      gearUsage = null
    }
    if (gearUsage !== null && gearUsage.plan_count === 0) {
      await archiveGearItem(itemId)
      return
    }
    setPendingArchive({ itemId, gearUsage })
  }

  async function archiveGearItem(itemId: string) {
    await changeGearItem(itemId, () => setGearArchived(itemId, true), "The item could not be archived.")
  }

  async function confirmArchive(archive: PendingArchive) {
    await archiveGearItem(archive.itemId)
    setPendingArchive(null)
  }

  function menuControlsFor(itemId: string): GearItemMenuControls {
    return {
      isMenuOpen: openMenuItemId === itemId,
      isChangePending: changingItemId === itemId,
      onToggleMenu: () => setOpenMenuItemId((currentItemId) => (currentItemId === itemId ? null : itemId)),
      onCloseMenu: () => setOpenMenuItemId(null),
      onSetDefault: (isDefault) =>
        void changeGearItem(itemId, () => setGearDefault(itemId, isDefault), "The default could not be changed."),
      onSetArchived: (isArchived) => {
        if (isArchived) {
          void requestArchive(itemId)
          return
        }
        void changeGearItem(itemId, () => setGearArchived(itemId, false), "The item could not be unarchived.")
      },
    }
  }

  const isLoading = inventory === null && loadErrorMessage === null
  const loadedInventory: GearInventory = inventory ?? {
    cameras: [],
    lenses: [],
    mount_adapters: [],
    camera_lens_fits: [],
  }
  // A body that was archived or removed since it was pressed is no longer selected.
  const selectedCamera =
    loadedInventory.cameras.find(
      (camera) => camera.item_id === selectedCameraItemId && !camera.is_archived,
    ) ?? null
  const shownCameras = loadedInventory.cameras.filter((camera) =>
    isItemShown(camera, showArchivedGear, searchText),
  )
  const shownLensesWithFits = loadedInventory.lenses
    .filter((lens) => isItemShown(lens, showArchivedGear, searchText))
    .map((lens) => ({ lens, lensFit: lensFitForCamera(loadedInventory, lens, selectedCamera) }))
  // With a body selected, the lenses that fit it come first.
  const sortedLensesWithFits = [
    ...shownLensesWithFits.filter(({ lensFit }) => lensFit.kind !== "incompatible"),
    ...shownLensesWithFits.filter(({ lensFit }) => lensFit.kind === "incompatible"),
  ]
  const shownMountAdapters = loadedInventory.mount_adapters.filter((mountAdapter) =>
    isItemShown(mountAdapter, showArchivedGear, searchText),
  )
  const allItems = [...loadedInventory.cameras, ...loadedInventory.lenses, ...loadedInventory.mount_adapters]
  const ownedItemCount = countOwnedGearItems(loadedInventory)
  const archivedItemCount = allItems.length - ownedItemCount
  const ownedItemCountLabel = ownedItemCount === 1 ? "1 item" : `${ownedItemCount} items`
  const fittingLensCount = shownLensesWithFits.filter(
    ({ lensFit }) => lensFit.kind === "native" || lensFit.kind === "adapted",
  ).length
  const showArchivedClassName = showArchivedGear
    ? `${showArchivedButtonClassName} border-primary/40 text-primary`
    : showArchivedButtonClassName
  const hasNoGear = !isLoading && allItems.length === 0

  function toggleSelectedCamera(cameraItemId: string) {
    setSelectedCameraItemId((currentItemId) => (currentItemId === cameraItemId ? null : cameraItemId))
  }

  return (
    <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} flex flex-col space-y-8 pb-24`}>
      <div className="flex flex-col gap-4 border-b border-surface-container-high/60 pb-6 page-expanded:flex-row page-expanded:items-center page-expanded:justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-headline-md font-semibold leading-none tracking-tight whitespace-nowrap text-on-surface">
            Gear
          </h1>
          <span className="rounded-full border border-surface-container-high bg-surface-container px-3 py-1 text-body-md whitespace-nowrap text-outline">
            {isLoading ? "…" : ownedItemCountLabel}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            searchText={searchText}
            onSearchTextChange={setSearchText}
            placeholder="Search gear…"
            ariaLabel="Search gear"
          />
          <Button
            type="button"
            aria-pressed={showArchivedGear}
            className={showArchivedClassName}
            onClick={() => setShowArchivedGear(!showArchivedGear)}
          >
            <MaterialIcon size="md" name="archive" className="text-outline" />
            <span>Show archived</span>
            <CountChip label={archivedItemCount} />
          </Button>
          <Button type="button" className={ADD_ITEM_BUTTON_CLASS_NAME} onClick={startAddingGear}>
            <MaterialIcon size="md" name="add" />
            <span>Add Item</span>
          </Button>
        </div>
      </div>

      {loadErrorMessage ? <ErrorMessage message={loadErrorMessage} onRetry={retryLoadInventory} /> : null}
      {changeErrorMessage ? <ErrorMessage message={changeErrorMessage} /> : null}

      {hasNoGear ? (
        <div className="flex flex-col items-center justify-center rounded-shape-lg border border-dashed border-surface-container-high bg-surface-container/50 px-4 py-16 text-center">
          <div className="mb-4">
            <GearCaseIllustration />
          </div>
          <h2 className="text-title-lg font-medium tracking-tight text-on-surface">No gear yet</h2>
          <p className="mt-2 max-w-sm text-body-lg text-on-surface-variant">
            Tell the assistant which cameras, lenses, and adapters you own, and save each one from its card.
          </p>
          <Button type="button" className={`mt-6 ${ADD_ITEM_BUTTON_CLASS_NAME}`} onClick={startAddingGear}>
            <MaterialIcon size="md" name="add" />
            <span>Add Item</span>
          </Button>
        </div>
      ) : null}

      {!isLoading && !hasNoGear ? (
        <>
          <GearSection
            iconName="photo_camera"
            title="Camera Bodies"
            shownItemCount={shownCameras.length}
            hint="Tap a body to see which lenses fit"
          >
            {shownCameras.length === 0 ? (
              <EmptySectionNotice>No camera bodies to show.</EmptySectionNotice>
            ) : (
              <div className={GEAR_CARD_GRID_CLASS_NAME}>
                {shownCameras.map((camera) => (
                  <CameraCard
                    key={camera.item_id}
                    camera={camera}
                    fittingLensCount={
                      loadedInventory.camera_lens_fits.filter((fit) => fit.camera_item_id === camera.item_id).length
                    }
                    isSelected={selectedCamera?.item_id === camera.item_id}
                    onSelect={() => toggleSelectedCamera(camera.item_id)}
                    menuControls={menuControlsFor(camera.item_id)}
                  />
                ))}
              </div>
            )}
          </GearSection>

          <GearSection
            iconName="lens"
            title="Lenses"
            shownItemCount={shownLensesWithFits.length}
            fitCountLabel={
              selectedCamera === null ? undefined : `${fittingLensCount} fit ${selectedCamera.model}`
            }
          >
            {sortedLensesWithFits.length === 0 ? (
              <EmptySectionNotice>No lenses to show.</EmptySectionNotice>
            ) : (
              <div className={GEAR_CARD_GRID_CLASS_NAME}>
                {sortedLensesWithFits.map(({ lens, lensFit }) => (
                  <LensCard
                    key={lens.item_id}
                    lens={lens}
                    lensFit={lensFit}
                    menuControls={menuControlsFor(lens.item_id)}
                  />
                ))}
              </div>
            )}
          </GearSection>

          <GearSection iconName="swap_horiz" title="Adapters" shownItemCount={shownMountAdapters.length}>
            {shownMountAdapters.length === 0 ? (
              <EmptySectionNotice>No mount adapters to show.</EmptySectionNotice>
            ) : (
              <div className={GEAR_CARD_GRID_CLASS_NAME}>
                {shownMountAdapters.map((mountAdapter) => (
                  <MountAdapterCard
                    key={mountAdapter.item_id}
                    mountAdapter={mountAdapter}
                    menuControls={menuControlsFor(mountAdapter.item_id)}
                  />
                ))}
              </div>
            )}
          </GearSection>
        </>
      ) : null}

      {isLoading ? <p className="text-body-md text-outline">Loading your gear…</p> : null}

      <UpcomingGearCategories />

      {pendingArchive === null ? null : (
        <ArchiveGearItemDialog
          gearUsage={pendingArchive.gearUsage}
          isPending={changingItemId === pendingArchive.itemId}
          onCancel={() => setPendingArchive(null)}
          onConfirm={() => void confirmArchive(pendingArchive)}
        />
      )}
    </div>
  )
}
