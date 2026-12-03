import { describe, expect, it } from "vitest"
import type { PlanReference, PlanReferenceFolder } from "../api/planReferenceTypes.ts"
import {
  applyArrangement,
  buildBoardGroups,
  findDropSideOnFolder,
  findDropSideOnReference,
  flattenBoardGroups,
  isArrangementDifferent,
  moveFolderToPosition,
  moveReferencesOntoReference,
  moveReferenceToPosition,
  moveReferencesToPosition,
  referenceIdsMovedWith,
  toReferenceArrangement,
} from "./moodboardBoard.ts"

function buildReference(overrides: Partial<PlanReference>): PlanReference {
  return {
    plan_reference_id: "reference-1",
    plan_id: "plan-1",
    plan_reference_folder_id: null,
    caption: "",
    tags: [],
    original_file_name: "",
    source_url: "",
    image_width_px: 400,
    image_height_px: 300,
    sort_position: 1,
    image_stored_at: "2026-10-20T00:00:00Z",
    created_at: "2026-10-20T00:00:00Z",
    updated_at: "2026-10-20T00:00:00Z",
    image_url: "/image",
    ...overrides,
  }
}

function buildFolder(overrides: Partial<PlanReferenceFolder>): PlanReferenceFolder {
  return {
    plan_reference_folder_id: "folder-1",
    plan_id: "plan-1",
    folder_name: "Light",
    sort_position: 1,
    created_at: "2026-10-20T00:00:00Z",
    updated_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

const lightFolder = buildFolder({ plan_reference_folder_id: "light", folder_name: "Light", sort_position: 1 })
const posesFolder = buildFolder({ plan_reference_folder_id: "poses", folder_name: "Poses", sort_position: 2 })

function referenceIdsOf(groups: ReturnType<typeof buildBoardGroups>): string[][] {
  return groups.map((group) => group.references.map((reference) => reference.plan_reference_id))
}

describe("buildBoardGroups", () => {
  it("puts unsorted pictures first and orders folders and pictures by sort position", () => {
    const groups = buildBoardGroups(
      [posesFolder, lightFolder],
      [
        buildReference({ plan_reference_id: "b", plan_reference_folder_id: "light", sort_position: 2 }),
        buildReference({ plan_reference_id: "a", plan_reference_folder_id: "light", sort_position: 1 }),
        buildReference({ plan_reference_id: "c", plan_reference_folder_id: null, sort_position: 1 }),
      ],
    )
    expect(groups.map((group) => group.folder?.plan_reference_folder_id ?? null)).toEqual([null, "light", "poses"])
    expect(referenceIdsOf(groups)).toEqual([["c"], ["a", "b"], []])
  })

  it("shows a picture of an unknown folder with the unsorted pictures", () => {
    const groups = buildBoardGroups([], [buildReference({ plan_reference_id: "a", plan_reference_folder_id: "gone" })])
    expect(referenceIdsOf(groups)).toEqual([["a"]])
  })
})

describe("flattenBoardGroups", () => {
  it("joins the unsorted pictures and then each folder's pictures into one group with no folder", () => {
    const groups = buildBoardGroups(
      [posesFolder, lightFolder],
      [
        buildReference({ plan_reference_id: "b", plan_reference_folder_id: "light", sort_position: 2 }),
        buildReference({ plan_reference_id: "a", plan_reference_folder_id: "light", sort_position: 1 }),
        buildReference({ plan_reference_id: "c", plan_reference_folder_id: null, sort_position: 1 }),
        buildReference({ plan_reference_id: "d", plan_reference_folder_id: "poses", sort_position: 1 }),
      ],
    )
    const flatGroup = flattenBoardGroups(groups)
    expect(flatGroup.folder).toBeNull()
    expect(flatGroup.references.map((reference) => reference.plan_reference_id)).toEqual(["c", "a", "b", "d"])
  })
})

describe("moveReferenceToPosition", () => {
  const groups = buildBoardGroups(
    [lightFolder, posesFolder],
    [
      buildReference({ plan_reference_id: "a", sort_position: 1 }),
      buildReference({ plan_reference_id: "b", sort_position: 2 }),
      buildReference({ plan_reference_id: "c", sort_position: 3 }),
      buildReference({ plan_reference_id: "d", plan_reference_folder_id: "light", sort_position: 1 }),
    ],
  )

  it("moves a picture later inside its group", () => {
    const movedGroups = moveReferenceToPosition(groups, "a", null, 2)
    expect(referenceIdsOf(movedGroups)).toEqual([["b", "c", "a"], ["d"], []])
  })

  it("moves a picture earlier inside its group", () => {
    const movedGroups = moveReferenceToPosition(groups, "c", null, 0)
    expect(referenceIdsOf(movedGroups)).toEqual([["c", "a", "b"], ["d"], []])
  })

  it("moves a picture into another folder at the given place", () => {
    const movedGroups = moveReferenceToPosition(groups, "b", "light", 0)
    expect(referenceIdsOf(movedGroups)).toEqual([["a", "c"], ["b", "d"], []])
  })

  it("puts a picture last when the place is past the end", () => {
    const movedGroups = moveReferenceToPosition(groups, "a", "poses", 99)
    expect(referenceIdsOf(movedGroups)).toEqual([["b", "c"], ["d"], ["a"]])
  })

  it("moves a picture out of a folder to the unsorted pictures", () => {
    const movedGroups = moveReferenceToPosition(groups, "d", null, 1)
    expect(referenceIdsOf(movedGroups)).toEqual([["a", "d", "b", "c"], [], []])
  })

  it("leaves the board alone for an unknown picture or folder", () => {
    expect(moveReferenceToPosition(groups, "missing", null, 0)).toBe(groups)
    expect(moveReferenceToPosition(groups, "a", "missing", 0)).toBe(groups)
  })
})

describe("referenceIdsMovedWith", () => {
  it("carries the whole selection when the dragged picture is selected", () => {
    expect(referenceIdsMovedWith("a", ["b", "a"])).toEqual(["b", "a"])
  })

  it("carries only the dragged picture when it is not selected", () => {
    expect(referenceIdsMovedWith("c", ["a", "b"])).toEqual(["c"])
  })
})

describe("moveReferencesToPosition and moveReferencesOntoReference", () => {
  const groups = buildBoardGroups(
    [lightFolder, posesFolder],
    [
      buildReference({ plan_reference_id: "a", sort_position: 1 }),
      buildReference({ plan_reference_id: "b", sort_position: 2 }),
      buildReference({ plan_reference_id: "c", sort_position: 3 }),
      buildReference({ plan_reference_id: "d", plan_reference_folder_id: "light", sort_position: 1 }),
      buildReference({ plan_reference_id: "e", plan_reference_folder_id: "poses", sort_position: 1 }),
    ],
  )

  it("moves pictures from different groups into one folder, in board order", () => {
    const movedGroups = moveReferencesToPosition(groups, ["e", "a", "d"], "poses", 99)
    expect(referenceIdsOf(movedGroups)).toEqual([["b", "c"], [], ["a", "d", "e"]])
  })

  it("moves pictures to a given place counted without them", () => {
    const movedGroups = moveReferencesToPosition(groups, ["a", "c"], null, 1)
    expect(referenceIdsOf(movedGroups)).toEqual([["b", "a", "c"], ["d"], ["e"]])
  })

  it("leaves the board alone when no picture or no folder is found", () => {
    expect(moveReferencesToPosition(groups, ["missing"], null, 0)).toBe(groups)
    expect(moveReferencesToPosition(groups, ["a"], "missing", 0)).toBe(groups)
  })

  it("puts pictures dragged from another folder before the picture they are dropped on", () => {
    const movedGroups = moveReferencesToPosition(groups, ["d", "e"], null, 1)
    expect(referenceIdsOf(movedGroups)).toEqual([["a", "d", "e", "b", "c"], [], []])
    expect(referenceIdsOf(moveReferencesOntoReference(groups, ["d", "e"], "d", "b"))).toEqual([
      ["a", "d", "e", "b", "c"],
      [],
      [],
    ])
  })

  it("puts pictures dragged from earlier in the same group after the picture they are dropped on", () => {
    const movedGroups = moveReferencesOntoReference(groups, ["a", "b"], "a", "c")
    expect(referenceIdsOf(movedGroups)).toEqual([["c", "a", "b"], ["d"], ["e"]])
  })

  it("matches dragging one picture onto another", () => {
    expect(referenceIdsOf(moveReferencesOntoReference(groups, ["c"], "c", "a"))).toEqual(
      referenceIdsOf(moveReferenceToPosition(groups, "c", null, 0)),
    )
  })

  it("changes nothing when the target picture is itself being moved", () => {
    expect(moveReferencesOntoReference(groups, ["a", "b"], "a", "b")).toBe(groups)
  })
})

describe("findDropSideOnReference", () => {
  const groups = buildBoardGroups(
    [lightFolder],
    [
      buildReference({ plan_reference_id: "a", sort_position: 1 }),
      buildReference({ plan_reference_id: "b", sort_position: 2 }),
      buildReference({ plan_reference_id: "c", sort_position: 3 }),
      buildReference({ plan_reference_id: "d", plan_reference_folder_id: "light", sort_position: 1 }),
    ],
  )

  it("lands after the target when dragged from earlier in the same group", () => {
    expect(findDropSideOnReference(groups, ["a"], "a", "c")).toBe("after")
  })

  it("lands before the target when dragged from later in the same group", () => {
    expect(findDropSideOnReference(groups, ["c"], "c", "a")).toBe("before")
  })

  it("lands before the target when dragged from another group", () => {
    expect(findDropSideOnReference(groups, ["d"], "d", "b")).toBe("before")
  })

  it("is null when the target is being moved or is not on the board", () => {
    expect(findDropSideOnReference(groups, ["a", "b"], "a", "b")).toBeNull()
    expect(findDropSideOnReference(groups, ["a"], "a", "missing")).toBeNull()
  })

  it("agrees with where moveReferencesOntoReference puts the picture", () => {
    const movedAfterGroups = moveReferencesOntoReference(groups, ["a"], "a", "c")
    expect(referenceIdsOf(movedAfterGroups)[0]).toEqual(["b", "c", "a"])
    const movedBeforeGroups = moveReferencesOntoReference(groups, ["c"], "c", "a")
    expect(referenceIdsOf(movedBeforeGroups)[0]).toEqual(["c", "a", "b"])
  })
})

describe("moveFolderToPosition", () => {
  const groups = buildBoardGroups([lightFolder, posesFolder], [])

  it("moves a folder below the next one and keeps the unsorted group first", () => {
    const movedGroups = moveFolderToPosition(groups, "light", 1)
    expect(movedGroups.map((group) => group.folder?.plan_reference_folder_id ?? null)).toEqual([
      null,
      "poses",
      "light",
    ])
  })

  it("leaves the board alone for an unknown folder", () => {
    expect(moveFolderToPosition(groups, "missing", 0)).toBe(groups)
  })
})

describe("findDropSideOnFolder", () => {
  const groups = buildBoardGroups([lightFolder, posesFolder], [])

  it("lands after the target when the folder is dragged from above it", () => {
    expect(findDropSideOnFolder(groups, "light", "poses")).toBe("after")
  })

  it("lands before the target when the folder is dragged from below it", () => {
    expect(findDropSideOnFolder(groups, "poses", "light")).toBe("before")
  })

  it("is null for the folder itself, the unsorted group, and unknown folders", () => {
    expect(findDropSideOnFolder(groups, "light", "light")).toBeNull()
    expect(findDropSideOnFolder(groups, "light", "missing")).toBeNull()
    expect(findDropSideOnFolder(groups, "missing", "light")).toBeNull()
  })

  it("agrees with where moveFolderToPosition puts the folder", () => {
    const movedGroups = moveFolderToPosition(groups, "light", 1)
    expect(movedGroups.map((group) => group.folder?.plan_reference_folder_id ?? null)).toEqual([
      null,
      "poses",
      "light",
    ])
  })
})

describe("toReferenceArrangement and isArrangementDifferent", () => {
  const groups = buildBoardGroups(
    [lightFolder, posesFolder],
    [
      buildReference({ plan_reference_id: "a", sort_position: 1 }),
      buildReference({ plan_reference_id: "b", plan_reference_folder_id: "poses", sort_position: 1 }),
    ],
  )

  it("names every folder and every group", () => {
    expect(toReferenceArrangement(groups)).toEqual({
      folder_ids: ["light", "poses"],
      reference_groups: [
        { plan_reference_folder_id: null, plan_reference_ids: ["a"] },
        { plan_reference_folder_id: "light", plan_reference_ids: [] },
        { plan_reference_folder_id: "poses", plan_reference_ids: ["b"] },
      ],
    })
  })

  it("reports no difference for an unchanged board and a difference after a move", () => {
    expect(isArrangementDifferent(groups, moveReferenceToPosition(groups, "a", null, 0))).toBe(false)
    expect(isArrangementDifferent(groups, moveReferenceToPosition(groups, "a", "light", 0))).toBe(true)
    expect(isArrangementDifferent(groups, moveFolderToPosition(groups, "light", 1))).toBe(true)
  })
})

describe("applyArrangement", () => {
  it("writes the folder and the place from 1 of every picture and folder", () => {
    const groups = buildBoardGroups(
      [lightFolder, posesFolder],
      [
        buildReference({ plan_reference_id: "a", sort_position: 1 }),
        buildReference({ plan_reference_id: "b", sort_position: 2 }),
      ],
    )
    const movedGroups = moveFolderToPosition(moveReferenceToPosition(groups, "a", "poses", 0), "light", 1)
    const { folders, references } = applyArrangement(movedGroups)
    expect(folders.map((folder) => [folder.plan_reference_folder_id, folder.sort_position])).toEqual([
      ["poses", 1],
      ["light", 2],
    ])
    const placeById = new Map(
      references.map((reference) => [
        reference.plan_reference_id,
        [reference.plan_reference_folder_id, reference.sort_position],
      ]),
    )
    expect(placeById.get("a")).toEqual(["poses", 1])
    expect(placeById.get("b")).toEqual([null, 1])
  })
})
