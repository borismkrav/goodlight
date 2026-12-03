import { describe, expect, it } from "vitest"
import {
  buildPlanPrintSearchParams,
  colorsOfThemeChoice,
  readPlanPrintOptions,
  sectionsPrintedAfterCoverOf,
} from "./planPrintOptions.ts"

describe("readPlanPrintOptions", () => {
  it("prints the tabs in tab bar order, once each, whatever order the address lists them in", () => {
    const searchParams = new URLSearchParams("sections=notes&sections=shots&sections=notes&color_scheme=dark")

    expect(readPlanPrintOptions(searchParams)).toEqual({
      sectionKeys: ["shots", "notes"],
      colorScheme: "dark",
      usesCustomColors: false,
      moodboardGrouping: "flat",
      timelineFormat: "list",
    })
  })

  it("drops a tab name it does not know, such as the Overview cover page", () => {
    const searchParams = new URLSearchParams("sections=overview&sections=kit&uses_custom_colors=true")

    expect(readPlanPrintOptions(searchParams)).toEqual({
      sectionKeys: ["kit"],
      colorScheme: "light",
      usesCustomColors: true,
      moodboardGrouping: "flat",
      timelineFormat: "list",
    })
  })

  it("prints the People tab between the Moodboard and the Notes, where the tab bar shows it", () => {
    const searchParams = new URLSearchParams("sections=notes&sections=people&sections=moodboard")

    expect(readPlanPrintOptions(searchParams).sectionKeys).toEqual(["moodboard", "people", "notes"])
  })

  it("prints the Light & Weather tab between the Timeline and the Notes, where the tab bar shows it", () => {
    const searchParams = new URLSearchParams("sections=notes&sections=conditions&sections=day")

    expect(readPlanPrintOptions(searchParams).sectionKeys).toEqual(["day", "conditions", "notes"])
  })

  it("reads the folders moodboard grouping and treats any other value as flat", () => {
    expect(readPlanPrintOptions(new URLSearchParams("moodboard_grouping=folders")).moodboardGrouping).toBe("folders")
    expect(readPlanPrintOptions(new URLSearchParams("moodboard_grouping=zigzag")).moodboardGrouping).toBe("flat")
  })

  it("reads the chart and both timeline formats and treats any other value as the list", () => {
    expect(readPlanPrintOptions(new URLSearchParams("timeline_format=gantt")).timelineFormat).toBe("gantt")
    expect(readPlanPrintOptions(new URLSearchParams("timeline_format=both")).timelineFormat).toBe("both")
    expect(readPlanPrintOptions(new URLSearchParams("timeline_format=poster")).timelineFormat).toBe("list")
    expect(readPlanPrintOptions(new URLSearchParams("")).timelineFormat).toBe("list")
  })

  it("reads back exactly what the export request wrote", () => {
    const planPrintOptions = {
      sectionKeys: ["moodboard" as const, "shots" as const, "day" as const],
      colorScheme: "dark" as const,
      usesCustomColors: true,
      moodboardGrouping: "folders" as const,
      timelineFormat: "both" as const,
    }

    const searchParams = buildPlanPrintSearchParams(planPrintOptions)

    expect(searchParams.toString()).toBe(
      "sections=moodboard&sections=shots&sections=day&color_scheme=dark&uses_custom_colors=true&moodboard_grouping=folders&timeline_format=both",
    )
    expect(readPlanPrintOptions(searchParams)).toEqual(planPrintOptions)
  })
})

describe("colorsOfThemeChoice", () => {
  it("prints Light and Dark with the colors the app ships with", () => {
    expect(colorsOfThemeChoice("light", "dark")).toEqual({ colorScheme: "light", usesCustomColors: false })
    expect(colorsOfThemeChoice("dark", "light")).toEqual({ colorScheme: "dark", usesCustomColors: false })
  })

  it("prints My theme in the scheme the app shows now, with the person's own colors", () => {
    expect(colorsOfThemeChoice("app", "light")).toEqual({ colorScheme: "light", usesCustomColors: true })
  })
})

describe("sectionsPrintedAfterCoverOf", () => {
  it("leaves the Notes tab out, because its notes print on the cover", () => {
    const printedSectionKeys = sectionsPrintedAfterCoverOf(["shots", "kit", "notes"]).map((section) => section.key)

    expect(printedSectionKeys).toEqual(["kit", "shots"])
  })
})
