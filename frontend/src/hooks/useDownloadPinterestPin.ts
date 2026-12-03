import { errorText } from "../api/apiClient.ts"
import { downloadPinterestPinImage } from "../api/pinterestClient.ts"
import type { PinterestPin } from "../api/pinterestTypes.ts"
import { useShowSnackbar } from "../contexts/snackbarContext.ts"
import { saveFileFromBlob } from "../saveFileFromBlob.ts"

// The file name Pinterest gives the picture, such as "dc5c45….jpg", which is the last
// part of its address. It keeps the picture's own ending (.jpg, .png), so the saved
// file opens in the right program.
function fileNameOfPin(pin: PinterestPin): string {
  const lastAddressPart = new URL(pin.image_url).pathname.split("/").pop()
  return lastAddressPart === undefined || lastAddressPart === "" ? "pinterest-picture.jpg" : lastAddressPart
}

// Returns the function that saves a Pinterest pin's picture to the person's computer,
// from the pin menu's "Save image". The browser shows its own download notice when the
// file arrives, so this one speaks only when it fails: the reason, with a Retry button.
// This is a different save from `useSavePinterestPin`, which puts a copy on a plan's
// mood board and not on the computer.
export function useDownloadPinterestPin() {
  const showSnackbar = useShowSnackbar()

  async function saveImageToComputer(pin: PinterestPin): Promise<void> {
    try {
      const imageBlob = await downloadPinterestPinImage(pin)
      saveFileFromBlob(imageBlob, fileNameOfPin(pin))
    } catch (error: unknown) {
      showSnackbar({
        tone: "error",
        message: errorText(error, "The picture could not be saved."),
        action: { label: "Retry", onClick: () => void saveImageToComputer(pin) },
      })
    }
  }

  return saveImageToComputer
}
