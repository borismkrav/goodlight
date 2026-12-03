// Hands a file the app holds in memory to the browser as a download, so it lands in
// the person's downloads folder under `fileName`. The object address is freed on the
// next turn, after the browser has started reading it.
export function saveFileFromBlob(fileBlob: Blob, fileName: string) {
  const objectUrl = URL.createObjectURL(fileBlob)
  const downloadLink = document.createElement("a")
  downloadLink.href = objectUrl
  downloadLink.download = fileName
  document.body.appendChild(downloadLink)
  downloadLink.click()
  downloadLink.remove()
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
}
