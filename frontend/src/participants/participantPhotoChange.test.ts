import { beforeEach, describe, expect, it, vi } from "vitest"
import type { Participant } from "../api/participantTypes.ts"
import { photoChangeThatShowsNoPhoto, sendPhotoChange, UNCHANGED_PHOTO } from "./participantPhotoChange.ts"

const { removeParticipantPhoto, uploadParticipantPhoto } = vi.hoisted(() => ({
  removeParticipantPhoto: vi.fn(),
  uploadParticipantPhoto: vi.fn(),
}))

vi.mock("../api/participantClient.ts", () => ({ removeParticipantPhoto, uploadParticipantPhoto }))

const MAYA = { participant_id: "participant-1", photo_url: null } as Participant
const MAYA_WITH_PHOTO = { ...MAYA, photo_url: "/api/participants/participant-1/photo?v=1" } as Participant

describe("photoChangeThatShowsNoPhoto", () => {
  it("deletes the stored photo of a contact that has one", () => {
    expect(photoChangeThatShowsNoPhoto("/api/participants/participant-1/photo?v=1")).toEqual({ kind: "remove" })
  })

  it("sends nothing for a contact with no stored photo, such as one being added", () => {
    expect(photoChangeThatShowsNoPhoto(null)).toEqual(UNCHANGED_PHOTO)
  })
})

describe("sendPhotoChange", () => {
  beforeEach(() => {
    removeParticipantPhoto.mockReset()
    uploadParticipantPhoto.mockReset()
  })

  it("makes no request when the photo is unchanged", async () => {
    expect(await sendPhotoChange(MAYA, UNCHANGED_PHOTO)).toBe(MAYA)
    expect(uploadParticipantPhoto).not.toHaveBeenCalled()
    expect(removeParticipantPhoto).not.toHaveBeenCalled()
  })

  it("uploads the picked file to the saved contact and returns the contact with its photo", async () => {
    const pickedFile = new File(["bytes"], "maya.png", { type: "image/png" })
    uploadParticipantPhoto.mockResolvedValue(MAYA_WITH_PHOTO)

    const participant = await sendPhotoChange(MAYA, { kind: "replace", file: pickedFile, previewUrl: "blob:preview" })

    expect(uploadParticipantPhoto).toHaveBeenCalledWith("participant-1", pickedFile)
    expect(participant).toBe(MAYA_WITH_PHOTO)
  })

  it("deletes the stored photo and returns the contact without it", async () => {
    removeParticipantPhoto.mockResolvedValue(MAYA)

    const participant = await sendPhotoChange(MAYA_WITH_PHOTO, { kind: "remove" })

    expect(removeParticipantPhoto).toHaveBeenCalledWith("participant-1")
    expect(participant).toBe(MAYA)
  })
})
