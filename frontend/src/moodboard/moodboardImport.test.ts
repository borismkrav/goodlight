import { describe, expect, it } from "vitest"
import type { PlanReference, PlanReferenceFolder } from "../api/planReferenceTypes.ts"
import {
  findFolderNamed,
  findReferenceWithSameFileName,
  folderNameOfPickedFolder,
  isPictureInPickedFolder,
  splitFilesByExistingName,
} from "./moodboardImport.ts"

function buildReference(overrides: Partial<PlanReference>): PlanReference {
  return {
    plan_reference_id: "reference-1",
    plan_id: "plan-1",
    plan_reference_folder_id: null,
    caption: "",
    tags: [],
    original_file_name: "IMG_1.jpg",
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

function buildFile(name: string, type = "image/jpeg", relativePath = ""): File {
  const file = new File(["x"], name, { type })
  Object.defineProperty(file, "webkitRelativePath", { value: relativePath })
  return file
}

function buildFolder(folderName: string): PlanReferenceFolder {
  return {
    plan_reference_folder_id: `folder-${folderName}`,
    plan_id: "plan-1",
    folder_name: folderName,
    sort_position: 1,
    created_at: "2026-10-20T00:00:00Z",
    updated_at: "2026-10-20T00:00:00Z",
  }
}

describe("findReferenceWithSameFileName", () => {
  it("finds the picture that came from a file with the same name", () => {
    const stored = buildReference({ plan_reference_id: "stored", original_file_name: "IMG_1.jpg" })

    expect(findReferenceWithSameFileName(buildFile("IMG_1.jpg"), [stored])).toBe(stored)
  })

  it("ignores letter case, because the same photo is sometimes saved as .JPG and .jpg", () => {
    const stored = buildReference({ original_file_name: "img_1.JPG" })

    expect(findReferenceWithSameFileName(buildFile("IMG_1.jpg"), [stored])).toBe(stored)
  })

  it("treats an accented letter written two ways as the same name", () => {
    const stored = buildReference({ original_file_name: "Café.jpg" })

    expect(findReferenceWithSameFileName(buildFile("Café.jpg"), [stored])).toBe(stored)
  })

  it("never matches a picture whose name was not kept", () => {
    const unnamed = buildReference({ original_file_name: "" })

    expect(findReferenceWithSameFileName(buildFile(""), [unnamed])).toBeUndefined()
    expect(findReferenceWithSameFileName(buildFile("IMG_1.jpg"), [unnamed])).toBeUndefined()
  })

  it("returns the first picture in board order when several share the name", () => {
    const first = buildReference({ plan_reference_id: "first" })
    const second = buildReference({ plan_reference_id: "second" })

    expect(findReferenceWithSameFileName(buildFile("IMG_1.jpg"), [first, second])).toBe(first)
  })
})

describe("splitFilesByExistingName", () => {
  it("separates new names from names already on the board and keeps the picked order", () => {
    const stored = buildReference({ original_file_name: "IMG_2.jpg" })
    const files = [buildFile("IMG_1.jpg"), buildFile("IMG_2.jpg"), buildFile("IMG_3.jpg")]

    const { newFiles, duplicateFiles } = splitFilesByExistingName(files, [stored])

    expect(newFiles.map((file) => file.name)).toEqual(["IMG_1.jpg", "IMG_3.jpg"])
    expect(duplicateFiles).toEqual([{ imageFile: files[1], existingReference: stored }])
  })

  it("does not call two picked files with one name duplicates of each other", () => {
    const files = [buildFile("IMG_1.jpg", "image/jpeg", "Day 1/IMG_1.jpg"), buildFile("IMG_1.jpg", "image/jpeg", "Day 2/IMG_1.jpg")]

    const { newFiles, duplicateFiles } = splitFilesByExistingName(files, [])

    expect(newFiles).toHaveLength(2)
    expect(duplicateFiles).toHaveLength(0)
  })
})

describe("isPictureInPickedFolder", () => {
  it("keeps pictures and drops notes, videos, and hidden files", () => {
    expect(isPictureInPickedFolder(buildFile("IMG_1.jpg", "image/jpeg"))).toBe(true)
    expect(isPictureInPickedFolder(buildFile("notes.txt", "text/plain"))).toBe(false)
    expect(isPictureInPickedFolder(buildFile("clip.mov", "video/quicktime"))).toBe(false)
    expect(isPictureInPickedFolder(buildFile(".DS_Store", ""))).toBe(false)
    expect(isPictureInPickedFolder(buildFile("._IMG_1.jpg", "image/jpeg"))).toBe(false)
  })
})

describe("folderNameOfPickedFolder", () => {
  it("is the first part of the path, also for a file in a subfolder", () => {
    const files = [buildFile("IMG_9.jpg", "image/jpeg", "Shoot day/Day 2/IMG_9.jpg")]

    expect(folderNameOfPickedFolder(files)).toBe("Shoot day")
  })

  it("is cut to the longest folder name the API stores", () => {
    const files = [buildFile("IMG_1.jpg", "image/jpeg", `${"a".repeat(80)}/IMG_1.jpg`)]

    expect(folderNameOfPickedFolder(files)).toHaveLength(60)
  })

  it("is null when the browser gave no path", () => {
    expect(folderNameOfPickedFolder([buildFile("IMG_1.jpg")])).toBeNull()
  })
})

describe("findFolderNamed", () => {
  it("finds a folder with the same name in any letter case", () => {
    const light = buildFolder("Light")

    expect(findFolderNamed([buildFolder("Poses"), light], "light")).toBe(light)
    expect(findFolderNamed([light], "Props")).toBeUndefined()
  })
})
