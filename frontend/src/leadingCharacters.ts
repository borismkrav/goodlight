// Takes the first characters of a text the way a reader counts them. JavaScript's
// `charAt` and `slice` count UTF-16 units, and an emoji or a letter with a
// separate accent mark takes two or more units, so `"🎉Party".charAt(0)` is half
// an emoji and shows as a broken box on an avatar.

const graphemeSegmenter = "Segmenter" in Intl ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null

// The text split into what a reader sees as one character each (a grapheme: an
// emoji with its skin-tone mark, a letter with its accent). When the browser has
// no `Intl.Segmenter`, the text is split by code point, which still never cuts an
// emoji in half.
function splitIntoReadableCharacters(text: string): string[] {
  if (graphemeSegmenter === null) {
    return Array.from(text)
  }
  return Array.from(graphemeSegmenter.segment(text), (segment) => segment.segment)
}

// The first `count` readable characters of the text, as one string. A text
// shorter than `count` is returned whole.
export function leadingCharactersOf(text: string, count: number): string {
  return splitIntoReadableCharacters(text).slice(0, count).join("")
}
