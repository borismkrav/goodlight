import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "../../api/apiClient.ts"
import { listReferenceFolders } from "../../api/planReferenceClient.ts"
import type { PlanReferenceFolder } from "../../api/planReferenceTypes.ts"
import { ContextMenu, ContextMenuItem, ContextSubmenu } from "../ContextMenu.tsx"
import type { ContextMenuPosition } from "../contextMenuPosition.ts"

// Where the person chose to save the pin: a folder of the mood board, or the
// unsorted pictures (`planReferenceFolderId` null). `destinationName` is the
// words for the notice that follows, such as "Light".
export type PinSaveDestination = {
  planReferenceFolderId: string | null
  destinationName: string
}

type PinterestPinMenuProps = {
  planId: string
  position: ContextMenuPosition
  // Why "Find similar" cannot be used on this pin, such as "10 panels open", or null
  // when it can. The item is disabled and shows the reason.
  findSimilarUnavailableReason: string | null
  onFindSimilar: () => void
  onSaveImage: () => void
  onSelectDestination: (destination: PinSaveDestination) => void
  onClose: () => void
}

// The right-click menu of a Pinterest pin (`ContextMenu`). "Find similar" opens a
// panel of pictures similar to the pin. "Save image" saves the picture to the
// person's computer. "Save to Moodboard" opens a submenu that lists the unsorted
// pictures and then each folder of the plan's mood board. The folders are read when
// the menu opens, so a folder made a moment ago is there. Choosing a destination
// starts the save and closes the menu.
export function PinterestPinMenu({
  planId,
  position,
  findSimilarUnavailableReason,
  onFindSimilar,
  onSaveImage,
  onSelectDestination,
  onClose,
}: PinterestPinMenuProps) {
  const [folders, setFolders] = useState<PlanReferenceFolder[] | null>(null)
  const [folderLoadErrorMessage, setFolderLoadErrorMessage] = useState<string | null>(null)

  // Reads the folders once, when the menu opens.
  useEffect(() => {
    const folderLoad = new AbortController()
    listReferenceFolders(planId, folderLoad.signal)
      .then(setFolders)
      .catch((error: unknown) => {
        if (!isRequestCancelled(error)) {
          setFolderLoadErrorMessage(errorText(error, "The folders could not be loaded."))
        }
      })
    return () => folderLoad.abort()
  }, [planId])

  return (
    <ContextMenu position={position} ariaLabel="Pinterest picture" onClose={onClose}>
      <ContextMenuItem
        iconName="image_search"
        label="Find similar"
        detail={findSimilarUnavailableReason ?? undefined}
        isDisabled={findSimilarUnavailableReason !== null}
        onSelect={onFindSimilar}
      />
      <ContextMenuItem iconName="download" label="Save image" onSelect={onSaveImage} />
      <ContextSubmenu iconName="bookmark_add" label="Save to Moodboard" submenuAriaLabel="Choose a folder">
        <ContextMenuItem
          iconName="photo_library"
          label="Unsorted pictures"
          onSelect={() => onSelectDestination({ planReferenceFolderId: null, destinationName: "the mood board" })}
        />
        {folders === null && folderLoadErrorMessage === null ? (
          <p className="px-4 py-2 text-body-sm text-outline">Loading folders…</p>
        ) : null}
        {folderLoadErrorMessage === null ? null : (
          <p role="alert" className="px-4 py-2 text-body-sm text-error">
            {folderLoadErrorMessage}
          </p>
        )}
        {(folders ?? []).map((folder) => (
          <ContextMenuItem
            key={folder.plan_reference_folder_id}
            iconName="folder"
            label={folder.folder_name}
            onSelect={() =>
              onSelectDestination({
                planReferenceFolderId: folder.plan_reference_folder_id,
                destinationName: `the folder ${folder.folder_name}`,
              })
            }
          />
        ))}
      </ContextSubmenu>
    </ContextMenu>
  )
}
