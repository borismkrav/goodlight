// A web address: `http://` or `https://`, then at least one character and no
// spaces. It is the only kind of link a note may hold. A link such as
// `javascript:alert(1)` would run code when it is clicked, so the editor's link
// plugin and the toolbar's link field both refuse anything else.
const WEB_ADDRESS_PATTERN = /^https?:\/\/\S+$/i

export function isNoteLinkAddress(typedAddress: string): boolean {
  return WEB_ADDRESS_PATTERN.test(typedAddress.trim())
}

// The address the person typed, made ready to link to: trimmed, with `https://`
// put in front when they left the scheme off, so `example.com/gallery` works.
// An address with another scheme, such as `mailto:`, is left alone and then
// refused by `isNoteLinkAddress`.
export function normalizeNoteLinkAddress(typedAddress: string): string {
  const trimmedAddress = typedAddress.trim()
  const hasScheme = /^[a-z][a-z0-9+.-]*:/i.test(trimmedAddress)
  return hasScheme ? trimmedAddress : `https://${trimmedAddress}`
}
