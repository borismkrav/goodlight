// The rule a page's search box uses to decide whether an item matches: the
// search text, ignoring case, accents and outer spaces, appears inside the
// item's name parts joined by spaces. The Plans page, the Gear page, the
// Contacts page and the plan's People tab share it, so typing the same text
// behaves the same way everywhere.

// The combining accent marks that Unicode normalization form D (NFD) splits off
// a Latin letter ("ë" becomes "e" plus U+0308). Only this range is removed. The
// voicing marks of Japanese kana (が is か plus U+3099) are outside it, and the
// text is put back together afterwards (NFC), so "か" does not match "が".
const COMBINING_ACCENT_MARKS = /[̀-ͯ]/g

// Latin letters that Unicode does not split into a letter and an accent, so NFD
// leaves "Łukasz" whole and "lukasz" would not find it. Each is written as the
// plain letters people type. The backend keeps the same list for place names
// (`_PLAIN_LETTERS_FOR_UNDECOMPOSABLE_LETTERS` in `backend/place/place_names.py`).
const PLAIN_LETTERS_FOR_UNDECOMPOSABLE_LETTERS: Record<string, string> = {
  ø: "o",
  æ: "ae",
  œ: "oe",
  ß: "ss",
  đ: "d",
  ð: "d",
  ł: "l",
  þ: "th",
  ı: "i",
}
const UNDECOMPOSABLE_LETTERS = new RegExp(`[${Object.keys(PLAIN_LETTERS_FOR_UNDECOMPOSABLE_LETTERS).join("")}]`, "g")

// Apostrophes are dropped and hyphens become spaces, so "obrien" finds
// "O'Brien" and "anne marie" finds "Anne-Marie".
const APOSTROPHES = /['’ʼ]/g
const HYPHENS = /[-‐‑–]/g

// Text in the form two spellings are compared in: lower case, with Latin accents
// removed, so "Zoë" and "zoe" give the same result, and with the punctuation
// people leave out of a name ignored. The original text is not changed; use
// this only to compare.
export function foldTextForComparison(text: string): string {
  const lowerCaseText = text.normalize("NFD").replace(COMBINING_ACCENT_MARKS, "").normalize("NFC").toLowerCase()
  return lowerCaseText
    .replace(UNDECOMPOSABLE_LETTERS, (letter) => PLAIN_LETTERS_FOR_UNDECOMPOSABLE_LETTERS[letter])
    .replace(APOSTROPHES, "")
    .replace(HYPHENS, " ")
}

// True when the search box is empty, or the joined name parts contain its text.
// A null part (a field the API left empty) is skipped.
export function namePartsMatchSearchText(searchText: string, nameParts: (string | null)[]): boolean {
  const foldedSearchText = foldTextForComparison(searchText.trim())
  if (foldedSearchText === "") {
    return true
  }
  const presentNameParts = nameParts.filter((namePart): namePart is string => namePart !== null)
  const foldedItemName = foldTextForComparison(presentNameParts.join(" "))
  return foldedItemName.includes(foldedSearchText)
}
