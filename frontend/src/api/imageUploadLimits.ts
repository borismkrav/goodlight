// The rules every picture upload in the app follows: the profile photo, a mood
// board reference, and a shot's reference image. The API repeats them in
// `backend/api/image_upload.py` and refuses a bigger file with a 413. The
// screens check first, so the person hears about a problem before a large
// upload starts. Keep `MAX_IMAGE_UPLOAD_BYTES` equal to the API's value.

const MAX_IMAGE_UPLOAD_MEGABYTES = 25
const MAX_IMAGE_UPLOAD_BYTES = MAX_IMAGE_UPLOAD_MEGABYTES * 1024 * 1024

// The file types a picker offers. The API reads any image Pillow can open, and
// these are the ones a phone or a laptop usually has.
export const ACCEPTED_IMAGE_TYPES = "image/jpeg,image/png,image/webp"

// The sentence that says why a picked file cannot be uploaded, or null when it
// can. A file dropped on a page ignores the picker's `accept` list, so the type
// is checked here too.
export function imageFileProblemOf(pickedFile: File): string | null {
  if (!pickedFile.type.startsWith("image/")) {
    return "That file is not an image."
  }
  if (pickedFile.size > MAX_IMAGE_UPLOAD_BYTES) {
    return `That picture is larger than ${MAX_IMAGE_UPLOAD_MEGABYTES} MB.`
  }
  return null
}
