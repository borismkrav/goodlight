// Checks that the frontend uses the design scales from `src/index.css`.
//
// The app has one scale for each kind of design value: spacing in whole 4px
// steps, three layout widths picked by the page container, named corner
// radii, named layers, named shadows and named motion durations. A class
// such as `p-2.5` or `z-[90]` skips the scale, and nothing else in the build
// would notice. This script reads every `.ts` and `.tsx` file under `src` and
// reports each use of an old or off-scale class, with its file and line, so
// the code can be moved to the scale one stage at a time.
//
// Two kinds of result:
//   - Scale findings (an off-scale class). `npm run lint` runs this script with
//     `--strict`, so any finding makes it exit 1. Without `--strict` the script
//     only reports, which is useful while looking at one rule at a time.
//   - Drift errors (two copies of one value that no longer match, such as a
//     motion duration in `index.css` and in `motionTokens.ts`). These always
//     exit 1.
//
// Usage:  node scripts/checkDesignScales.mjs [--list] [--strict]
//   --list    print every finding with file:line instead of only the counts
//   --strict  exit 1 when there is any scale finding (what `npm run lint` uses)
//
// A line that must break a rule, such as canvas or chart code, is allowed by
// writing `design-scale-ignore: <reason>` in a comment on that line or on the
// line above it.

import { readdirSync, readFileSync } from "node:fs"
import { dirname, join, relative } from "node:path"
import { fileURLToPath } from "node:url"

const frontendDirectory = join(dirname(fileURLToPath(import.meta.url)), "..")
const sourceDirectory = join(frontendDirectory, "src")
const shouldListEveryFinding = process.argv.includes("--list")
const isStrictMode = process.argv.includes("--strict")
const ignoreMarker = "design-scale-ignore"

// The Tailwind class prefixes that set spacing: padding, margin, gap and the
// space between children. Optional suffixes are the sides (`x`, `y`, `t`,
// `b`, `l`, `r`, `s`, `e`).
const spacingPrefixPattern = String.raw`(?:p[xytblrse]?|m[xytblrse]?|gap(?:-[xy])?|space-[xy])`

// Each rule has a name, the patterns that find an off-scale class, and the
// sentence that tells the reader what to write instead.
const scaleRules = [
  {
    ruleName: "half-step-spacing",
    patterns: [new RegExp(String.raw`(?<![\w-])-?${spacingPrefixPattern}-\d+\.5(?![\w.])`, "g")],
    fixHint: "Spacing moves in whole 4px steps. Use the nearest whole step, such as 1, 2, 3 or 4.",
  },
  {
    ruleName: "arbitrary-spacing",
    patterns: [new RegExp(String.raw`(?<![\w-])-?${spacingPrefixPattern}-(?:\[[^\]]*\]|px)(?![\w-])`, "g")],
    fixHint: "Use a whole spacing step, such as p-1 (4px) or gap-4 (16px), not a pixel value.",
  },
  {
    ruleName: "named-space-token",
    patterns: [new RegExp(String.raw`(?<![\w-])-?${spacingPrefixPattern}-space-(?:xs|sm|md|lg|xl)(?![\w-])`, "g")],
    fixHint: "The space-xs to space-xl tokens are being removed. Use the number: gap-space-lg is gap-6.",
  },
  {
    ruleName: "window-breakpoint-in-content",
    patterns: [new RegExp(String.raw`(?<![\w@])(?:max-)?(?:sm|md|lg|xl|2xl):(?=[^\s,])`, "g")],
    fixHint: "Page content reads the page container: use page-medium:, page-expanded: or a layout-grid span.",
  },
  {
    ruleName: "numeric-z-index",
    patterns: [
      new RegExp(String.raw`(?<![\w-])z-(?:\d+|\[[^\]]+\])(?![\w-])`, "g"),
      new RegExp(String.raw`zIndex\s*[:=]\s*(?:\d+|["']\d+["'])`, "g"),
    ],
    fixHint: "Use a named layer: layer-menu, layer-dialog, layer-tooltip (or var(--layer-menu) in a style).",
  },
  {
    ruleName: "old-corner-radius",
    patterns: [
      new RegExp(String.raw`(?<![\w-])rounded(?![\w-])`, "g"),
      new RegExp(
        String.raw`(?<![\w-])rounded(?:-(?:s|e|t|r|b|l|ss|se|ee|es|tl|tr|br|bl))?-(?:xs|sm|md|lg|xl|2xl|3xl|4xl)(?![\w-])`,
        "g",
      ),
      new RegExp(String.raw`(?<![\w-])rounded(?:-[a-z]{1,2})?-\[`, "g"),
    ],
    fixHint: "Use a shape step: rounded-shape-xs, -sm, -md or -lg (or rounded-full for a pill or circle).",
  },
  {
    ruleName: "tailwind-shadow-size",
    patterns: [
      new RegExp(String.raw`(?<![\w-])shadow(?:-(?:2xs|xs|sm|md|lg|xl|2xl|inner))?(?![\w-])`, "g"),
      new RegExp(String.raw`(?<![\w-])shadow-\[`, "g"),
    ],
    fixHint: "Use shadow-raised, shadow-floating or shadow-overlay; shadow-glow-* marks a selected element.",
  },
  {
    ruleName: "numeric-duration",
    patterns: [new RegExp(String.raw`(?<![\w-])duration-(?:\d+|\[[^\]]+\])(?![\w-])`, "g")],
    fixHint: "Use duration-short, duration-medium or duration-long.",
  },
  {
    ruleName: "old-easing-curve",
    patterns: [new RegExp(String.raw`(?<![\w-])ease-(?:in|out|in-out)(?![\w-])`, "g")],
    fixHint: "Use ease-standard or ease-emphasized.",
  },
]

// Returns every `.ts` and `.tsx` file under `src`, as absolute paths.
function listSourceFilePaths() {
  const entryNames = readdirSync(sourceDirectory, { recursive: true })
  const sourceFileNames = entryNames.filter((entryName) => /\.(ts|tsx)$/.test(entryName))
  return sourceFileNames.map((sourceFileName) => join(sourceDirectory, sourceFileName))
}

// A line that is only a comment cannot hold a class, so the rules skip it.
// Without this, a comment that says "md: breakpoint" would be reported.
function isCommentOnlyLine(sourceLine) {
  const trimmedLine = sourceLine.trimStart()
  return trimmedLine.startsWith("//") || trimmedLine.startsWith("*") || trimmedLine.startsWith("/*")
}

// Removes a comment written after code on the same line, so words in it are
// not read as classes. A comment starts at a space, two slashes and a space,
// which a URL such as `https://` does not contain.
function removeTrailingComment(sourceLine) {
  return sourceLine.replace(/\s\/\/\s.*$/, "")
}

// Collects the scale findings of one file: one entry per matched class.
function findScaleFindingsInFile(sourceFilePath) {
  const sourceLines = readFileSync(sourceFilePath, "utf8").split("\n")
  const findings = []

  sourceLines.forEach((sourceLine, lineIndex) => {
    if (isCommentOnlyLine(sourceLine)) {
      return
    }
    const previousLine = lineIndex > 0 ? sourceLines[lineIndex - 1] : ""
    const isIgnored = sourceLine.includes(ignoreMarker) || previousLine.includes(ignoreMarker)
    if (isIgnored) {
      return
    }

    const lineWithoutComment = removeTrailingComment(sourceLine)
    for (const scaleRule of scaleRules) {
      for (const pattern of scaleRule.patterns) {
        for (const match of lineWithoutComment.matchAll(pattern)) {
          findings.push({
            ruleName: scaleRule.ruleName,
            filePath: relative(frontendDirectory, sourceFilePath),
            lineNumber: lineIndex + 1,
            matchedText: match[0],
          })
        }
      }
    }
  })

  return findings
}

// Reads the first capture group of `pattern` in `text`, or null when the
// pattern does not match.
function readFirstCapture(text, pattern) {
  const match = text.match(pattern)
  return match ? match[1] : null
}

// Compares the numbers that are written twice and returns one sentence for
// each pair that differs. The pairs are the motion timings (`index.css` for
// CSS, `motionTokens.ts` for the `motion` library) and the page widths (the
// `window-*` breakpoint tokens, the `page-*` variants and the layout grid,
// which all have to switch at the same widths).
function findDriftErrors() {
  const driftErrors = []
  const stylesheetText = readFileSync(join(sourceDirectory, "index.css"), "utf8")
  const motionTokensText = readFileSync(join(sourceDirectory, "motionTokens.ts"), "utf8")

  for (const durationName of ["short", "medium", "long"]) {
    const cssMilliseconds = readFirstCapture(stylesheetText, new RegExp(`--duration-${durationName}:\\s*(\\d+)ms`))
    const typescriptSeconds = readFirstCapture(
      motionTokensText,
      new RegExp(`MOTION_DURATION_${durationName.toUpperCase()}_SECONDS\\s*=\\s*([\\d.]+)`),
    )
    const typescriptMilliseconds = typescriptSeconds === null ? null : Math.round(Number(typescriptSeconds) * 1000)
    if (cssMilliseconds === null || typescriptMilliseconds !== Number(cssMilliseconds)) {
      driftErrors.push(
        `Motion duration "${durationName}": index.css has ${cssMilliseconds}ms, motionTokens.ts has ${typescriptMilliseconds}ms.`,
      )
    }
  }

  for (const easeName of ["standard", "emphasized"]) {
    const cssCurve = readFirstCapture(stylesheetText, new RegExp(`--ease-${easeName}:\\s*cubic-bezier\\(([^)]+)\\)`))
    const typescriptCurve = readFirstCapture(
      motionTokensText,
      new RegExp(`MOTION_EASE_${easeName.toUpperCase()}\\s*=\\s*\\[([^\\]]+)\\]`),
    )
    const normalizeCurve = (curveText) => (curveText === null ? null : curveText.split(",").map(Number).join(","))
    if (normalizeCurve(cssCurve) === null || normalizeCurve(cssCurve) !== normalizeCurve(typescriptCurve)) {
      driftErrors.push(
        `Motion curve "${easeName}": index.css has [${cssCurve}], motionTokens.ts has [${typescriptCurve}].`,
      )
    }
  }

  for (const widthClassName of ["medium", "expanded", "large", "xlarge"]) {
    const windowBreakpointWidth = readFirstCapture(
      stylesheetText,
      new RegExp(`--breakpoint-window-${widthClassName}:\\s*([\\d.]+rem)`),
    )
    const pageVariantWidth = readFirstCapture(
      stylesheetText,
      new RegExp(`@custom-variant page-${widthClassName}\\s*\\{\\s*@container page \\(width >= ([\\d.]+rem)\\)`),
    )
    if (windowBreakpointWidth === null || windowBreakpointWidth !== pageVariantWidth) {
      driftErrors.push(
        `Width class "${widthClassName}": --breakpoint-window-${widthClassName} is ${windowBreakpointWidth}, page-${widthClassName} switches at ${pageVariantWidth}.`,
      )
    }
  }

  // The same four widths are also written in the TypeScript hook that the shell uses to
  // decide how the sidebar and the session drawer behave.
  const windowWidthHookText = readFileSync(join(sourceDirectory, "hooks", "useWindowWidth.ts"), "utf8")
  for (const widthClassName of ["medium", "expanded", "large", "xlarge"]) {
    const cssWidthRems = readFirstCapture(stylesheetText, new RegExp(`--breakpoint-window-${widthClassName}:\\s*([\\d.]+)rem`))
    const hookWidthRems = readFirstCapture(windowWidthHookText, new RegExp(`${widthClassName}:\\s*([\\d.]+),`))
    if (cssWidthRems === null || Number(cssWidthRems) !== Number(hookWidthRems)) {
      driftErrors.push(
        `Width class "${widthClassName}": --breakpoint-window-${widthClassName} is ${cssWidthRems}rem in index.css, but useWindowWidth.ts says ${hookWidthRems}rem.`,
      )
    }
  }

  const layoutGridText = readFirstCapture(stylesheetText, /(@utility layout-grid \{[\s\S]*?\n\})/)
  const layoutGridWidths = layoutGridText === null ? [] : [...layoutGridText.matchAll(/width >= ([\d.]+rem)/g)].map((match) => match[1])
  const mediumWidth = readFirstCapture(stylesheetText, /--breakpoint-window-medium:\s*([\d.]+rem)/)
  const expandedWidth = readFirstCapture(stylesheetText, /--breakpoint-window-expanded:\s*([\d.]+rem)/)
  const layoutGridSwitchesAtWidths = layoutGridWidths.join(" and ")
  if (layoutGridSwitchesAtWidths !== `${mediumWidth} and ${expandedWidth}`) {
    driftErrors.push(
      `layout-grid switches at ${layoutGridSwitchesAtWidths || "no width"}, but the medium and expanded widths are ${mediumWidth} and ${expandedWidth}.`,
    )
  }

  return driftErrors
}

const allFindings = listSourceFilePaths().flatMap(findScaleFindingsInFile)
const driftErrors = findDriftErrors()

console.log("Design scale check")
for (const scaleRule of scaleRules) {
  const ruleFindings = allFindings.filter((finding) => finding.ruleName === scaleRule.ruleName)
  console.log(`  ${scaleRule.ruleName}: ${ruleFindings.length}`)
  if (ruleFindings.length > 0) {
    console.log(`    ${scaleRule.fixHint}`)
  }
  if (shouldListEveryFinding) {
    for (const finding of ruleFindings) {
      console.log(`    ${finding.filePath}:${finding.lineNumber}  ${finding.matchedText}`)
    }
  }
}
console.log(`  total scale findings: ${allFindings.length}${shouldListEveryFinding ? "" : "  (run with --list for file:line)"}`)

for (const driftError of driftErrors) {
  console.error(`DRIFT: ${driftError}`)
}

const hasDriftErrors = driftErrors.length > 0
const failsOnScaleFindings = isStrictMode && allFindings.length > 0
process.exit(hasDriftErrors || failsOnScaleFindings ? 1 : 0)
