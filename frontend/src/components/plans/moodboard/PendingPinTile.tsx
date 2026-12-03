import type { PendingPinSave } from "../../../moodboard/pinterestPinSaves.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { MOODBOARD_FILLED_TILE_CLASS_NAME, MOODBOARD_TILE_SHAPE_CLASS_NAME } from "./moodboardTileStyles.ts"

type PendingPinTileProps = {
  pendingPinSave: PendingPinSave
}

// A Pinterest pin that the server is saving to the board, drawn in the grid where
// the picture will appear. The pin's small picture is shown dimmed under "Saving…",
// so the person sees which pin it is. Saving takes a second or two, because the
// server downloads the picture from Pinterest and shrinks it. When it ends, the
// plan's references are loaded again and the saved `ReferenceTile` takes this
// tile's place. A save that fails shows a notice with Retry (`useSavePinterestPin`),
// so this tile has no failed state.
export function PendingPinTile({ pendingPinSave }: PendingPinTileProps) {
  return (
    <figure className={`${MOODBOARD_TILE_SHAPE_CLASS_NAME} ${MOODBOARD_FILLED_TILE_CLASS_NAME}`}>
      <img
        alt=""
        src={pendingPinSave.pin.thumbnail_url}
        referrerPolicy="no-referrer"
        className="absolute inset-0 size-full object-cover opacity-40"
      />
      <div role="status" className="absolute inset-0 flex flex-col items-center justify-center gap-2 p-3 text-center">
        <MaterialIcon size="lg" name="progress_activity" className="animate-spin text-primary" />
        <span className="text-body-md text-on-surface">Saving…</span>
      </div>
    </figure>
  )
}
