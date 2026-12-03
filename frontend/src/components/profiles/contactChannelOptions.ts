import {
  si500px,
  siBehance,
  siBluesky,
  siFacebook,
  siFlickr,
  siInstagram,
  siPinterest,
  siSignal,
  siSnapchat,
  siTelegram,
  siThreads,
  siTiktok,
  siVimeo,
  siVsco,
  siWhatsapp,
  siX,
  siYoutube,
} from "simple-icons"
import type { BrandLogo } from "../BrandIcon.tsx"
import type { ContactChannelType } from "../../api/types.ts"

// What kind of text a contact address is. It decides the keyboard a phone
// shows, the hint in the empty field, and whether the address is shown with
// an `@` in front. The API applies the matching check to each kind.
export type ContactAddressKind = "email" | "phone_number" | "social_handle" | "website"

// LinkedIn's "in" logo. `simple-icons` removed it at LinkedIn's request, so its
// SVG path is kept here, in the same 24-unit square the package uses.
const linkedInLogo: BrandLogo = {
  path: "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z",
}

// Where a channel's icon comes from: a Material Symbols name for a generic
// channel such as email, or a logo for a company, from `simple-icons` or,
// for LinkedIn, from `linkedInLogo`.
export type ContactChannelIconSource =
  | { source: "material"; materialIconName: string }
  | { source: "brand"; brandIcon: BrandLogo }

export type ContactChannelOption = {
  channelType: ContactChannelType
  label: string
  addressKind: ContactAddressKind
  icon: ContactChannelIconSource
}

function materialIcon(materialIconName: string): ContactChannelIconSource {
  return { source: "material", materialIconName }
}

function brandIcon(brandIconData: BrandLogo): ContactChannelIconSource {
  return { source: "brand", brandIcon: brandIconData }
}

// Every channel type, in the order the type dropdown lists them: the direct
// ways to reach someone first, then a website, then social media. The values
// match the check `ck_contact_channel_channel_type` on
// `planner.contact_channel`.
export const contactChannelOptions: ContactChannelOption[] = [
  { channelType: "email", label: "Email", addressKind: "email", icon: materialIcon("mail") },
  { channelType: "mobile", label: "Mobile", addressKind: "phone_number", icon: materialIcon("smartphone") },
  { channelType: "phone", label: "Phone", addressKind: "phone_number", icon: materialIcon("call") },
  { channelType: "whatsapp", label: "WhatsApp", addressKind: "phone_number", icon: brandIcon(siWhatsapp) },
  { channelType: "signal", label: "Signal", addressKind: "phone_number", icon: brandIcon(siSignal) },
  { channelType: "telegram", label: "Telegram", addressKind: "social_handle", icon: brandIcon(siTelegram) },
  { channelType: "website", label: "Website", addressKind: "website", icon: materialIcon("language") },
  { channelType: "instagram", label: "Instagram", addressKind: "social_handle", icon: brandIcon(siInstagram) },
  { channelType: "threads", label: "Threads", addressKind: "social_handle", icon: brandIcon(siThreads) },
  { channelType: "tiktok", label: "TikTok", addressKind: "social_handle", icon: brandIcon(siTiktok) },
  { channelType: "x", label: "X", addressKind: "social_handle", icon: brandIcon(siX) },
  { channelType: "bluesky", label: "Bluesky", addressKind: "social_handle", icon: brandIcon(siBluesky) },
  { channelType: "facebook", label: "Facebook", addressKind: "social_handle", icon: brandIcon(siFacebook) },
  { channelType: "linkedin", label: "LinkedIn", addressKind: "social_handle", icon: brandIcon(linkedInLogo) },
  { channelType: "youtube", label: "YouTube", addressKind: "social_handle", icon: brandIcon(siYoutube) },
  { channelType: "vimeo", label: "Vimeo", addressKind: "social_handle", icon: brandIcon(siVimeo) },
  { channelType: "behance", label: "Behance", addressKind: "social_handle", icon: brandIcon(siBehance) },
  { channelType: "flickr", label: "Flickr", addressKind: "social_handle", icon: brandIcon(siFlickr) },
  { channelType: "five_hundred_px", label: "500px", addressKind: "social_handle", icon: brandIcon(si500px) },
  { channelType: "vsco", label: "VSCO", addressKind: "social_handle", icon: brandIcon(siVsco) },
  { channelType: "pinterest", label: "Pinterest", addressKind: "social_handle", icon: brandIcon(siPinterest) },
  { channelType: "snapchat", label: "Snapchat", addressKind: "social_handle", icon: brandIcon(siSnapchat) },
]

// The option for one channel type. Every type has an option, so the lookup
// always finds one.
export function contactChannelOptionOf(channelType: ContactChannelType): ContactChannelOption {
  const matchingOption = contactChannelOptions.find((option) => option.channelType === channelType)
  return matchingOption ?? contactChannelOptions[0]
}

// The address as the contact list shows it. A handle is stored without its
// `@`, so the `@` is put back here; every other address is shown as stored.
export function displayedContactAddressOf(channelType: ContactChannelType, contactAddress: string): string {
  const isSocialHandle = contactChannelOptionOf(channelType).addressKind === "social_handle"
  return isSocialHandle ? `@${contactAddress}` : contactAddress
}

// The start of a profile's web address on each social network. The handle is
// added to the end of it, so `https://www.instagram.com/` and `maya.shoots`
// make `https://www.instagram.com/maya.shoots`. Types that are not social media
// (email, phone, website) have no entry, and so no link.
const profileUrlPrefixByChannelType: Partial<Record<ContactChannelType, string>> = {
  telegram: "https://t.me/",
  instagram: "https://www.instagram.com/",
  threads: "https://www.threads.com/@",
  tiktok: "https://www.tiktok.com/@",
  x: "https://x.com/",
  bluesky: "https://bsky.app/profile/",
  facebook: "https://www.facebook.com/",
  linkedin: "https://www.linkedin.com/",
  youtube: "https://www.youtube.com/@",
  vimeo: "https://vimeo.com/",
  behance: "https://www.behance.net/",
  flickr: "https://www.flickr.com/people/",
  five_hundred_px: "https://500px.com/p/",
  vsco: "https://vsco.co/",
  pinterest: "https://www.pinterest.com/",
  snapchat: "https://www.snapchat.com/add/",
}

// The web address of a social media profile, or null for a channel that is not
// social media. A handle is free text, so each part between `/` is encoded and
// the text cannot change which site the link opens. The slashes stay, because a
// LinkedIn address is stored as `in/maya-lens` or `company/studio-name`. A
// LinkedIn name typed with no `/` is a person's profile, so `in/` is put in
// front of it.
export function contactChannelProfileUrlOf(channelType: ContactChannelType, contactAddress: string): string | null {
  const profileUrlPrefix = profileUrlPrefixByChannelType[channelType]
  if (profileUrlPrefix === undefined) {
    return null
  }
  const isBareLinkedInName = channelType === "linkedin" && !contactAddress.includes("/")
  const profilePath = isBareLinkedInName ? `in/${contactAddress}` : contactAddress
  const encodedProfilePath = profilePath.split("/").map(encodeURIComponent).join("/")
  return `${profileUrlPrefix}${encodedProfilePath}`
}

// The address to keep when the person switches a row to another channel type.
// A phone number is typed into its own field with a flag and a country code,
// and it is stored as digits with a `+`. That form is meaningless as an email
// or a handle, and an email or a handle is meaningless as a phone number, so a
// switch between a phone type and any other type starts the address over.
// Switching between two phone types (Mobile to WhatsApp), or between two
// non-phone types (Instagram to Threads), keeps what was typed.
export function addressKeptWhenTypeChanges({
  previousChannelType,
  nextChannelType,
  contactAddress,
}: {
  previousChannelType: ContactChannelType
  nextChannelType: ContactChannelType
  contactAddress: string
}): string {
  const wasPhoneNumber = contactChannelOptionOf(previousChannelType).addressKind === "phone_number"
  const isPhoneNumber = contactChannelOptionOf(nextChannelType).addressKind === "phone_number"
  return wasPhoneNumber === isPhoneNumber ? contactAddress : ""
}
