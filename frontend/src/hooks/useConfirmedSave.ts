import { useState } from "react"

// The state of a form whose request is made by its parent, which shows any error
// itself and answers with whether the change was stored. `save` runs the request
// and keeps `isSaving` true while it runs, which the form uses to disable its
// fields and buttons. When the request answers true, `onSaved` runs, usually to
// close the form; when it answers false the form stays as it is with the
// person's input, so they can correct it. A second `save` while one is running
// is refused, so a double click cannot send the same change twice.
export function useConfirmedSave({ onSaved }: { onSaved?: () => void } = {}) {
  const [isSaving, setIsSaving] = useState(false)

  async function save(request: () => Promise<boolean>) {
    if (isSaving) {
      return
    }
    setIsSaving(true)
    let wasSaved = false
    try {
      wasSaved = await request()
    } finally {
      setIsSaving(false)
    }
    if (wasSaved) {
      onSaved?.()
    }
  }

  return { isSaving, save }
}
