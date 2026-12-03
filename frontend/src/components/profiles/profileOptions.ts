import type { PersonGenre, PersonLevel } from "../../api/types.ts"

// The skill levels and genres a person can choose, in the order they are
// shown, with the icon and short description for each. Onboarding and the
// settings page both render these lists, so a person sees the same choices in
// both places. The values match the checks on `planner.person`.

export type PersonLevelOption = { level: PersonLevel; iconName: string; description: string }

export const personLevelOptions: PersonLevelOption[] = [
  { level: "hobbyist", iconName: "photo_camera", description: "Creative enthusiast" },
  { level: "beginner", iconName: "center_focus_weak", description: "Casual capture & learning" },
  { level: "mid", iconName: "auto_awesome", description: "Experienced manual mastery" },
  { level: "professional", iconName: "hotel_class", description: "Commercial & client grade" },
]

export type PersonGenreOption = { genre: PersonGenre; iconName: string }

export const personGenreOptions: PersonGenreOption[] = [
  { genre: "portrait", iconName: "person" },
  { genre: "fashion", iconName: "styler" },
  { genre: "editorial", iconName: "auto_stories" },
  { genre: "lifestyle", iconName: "coffee" },
  { genre: "wildlife", iconName: "pets" },
  { genre: "nature", iconName: "forest" },
  { genre: "landscapes", iconName: "landscape" },
  { genre: "sky", iconName: "wb_twilight" },
]
