import type { Person, PersonGenre, PersonLevel } from "../../api/types.ts"
import { leadingCharactersOf } from "../../leadingCharacters.ts"

export const personLevelLabels: Record<PersonLevel, string> = {
  hobbyist: "Hobbyist",
  beginner: "Beginner",
  mid: "Mid",
  professional: "Professional",
}

export const personGenreLabels: Record<PersonGenre, string> = {
  portrait: "Portrait",
  fashion: "Fashion",
  editorial: "Editorial",
  lifestyle: "Lifestyle",
  wildlife: "Wildlife",
  nature: "Nature",
  landscapes: "Landscapes",
  sky: "Sky",
}

export function fullNameOf(person: Person): string {
  return `${person.first_name} ${person.last_name}`.trim()
}

// Two letters for the round badge: the first letter of the first name and of
// the last name, or the first two letters when there is no last name. Letters
// are counted as a reader sees them, so an emoji is never cut in half.
export function initialsOf(person: Pick<Person, "first_name" | "last_name">): string {
  const firstInitial = leadingCharactersOf(person.first_name, 1)
  const lastInitial = leadingCharactersOf(person.last_name, 1)
  const initials = lastInitial === "" ? leadingCharactersOf(person.first_name, 2) : firstInitial + lastInitial
  return initials.toUpperCase()
}

// The line under a name: the skill level and up to two genres, joined by
// " · ". A person who skipped the skill step has only the genres, and a
// person who skipped both has no line.
export function profileSummaryOf(person: Person): string {
  const summaryParts: string[] = []
  if (person.level !== null) {
    summaryParts.push(personLevelLabels[person.level])
  }
  const shownGenres = person.genres.slice(0, 2).map((genre) => personGenreLabels[genre])
  summaryParts.push(...shownGenres)
  return summaryParts.join(" · ")
}
