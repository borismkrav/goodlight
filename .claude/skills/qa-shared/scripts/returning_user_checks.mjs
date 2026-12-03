// Scripted checks for a person who comes back after months. It uses no AI and costs nothing.
//
// A returning person's browser still remembers things from the last visit: which profile was chosen, which session was
// open, which session each plan last used. Months later those can point at things that no longer exist, and the person's
// own account holds only old plans. This plants such stale values and records what the screen shows.
//
// Usage (project root as the current folder). Copy this file and faults.mjs into <WORK>/pw/ first, so that
// `playwright-core` resolves, then:
//   node <WORK>/pw/returning_user_checks.mjs <returning_person_id> <shots_dir>
// The returning person is the one seeded with `--future-days 0` (every plan is in the past), see "Rosalind Vance" in ../stack.md.
//
// How to read the output: one JSON line per case with the final URL and what the person saw.
//   visibleTextLength 0                      a blank page.
//   errorSentence null where the case should say something  nothing was explained.
//   problems                                 console errors, uncaught errors and failed requests on that page.
//   saysNoPlansMatch                         the plans page shows its empty state. For the returning person that is a finding:
//                                            every plan is in the past, so a default filter may be hiding all of them.
import { chromium } from "playwright-core"
import { collectProblems, describeScreen } from "./faults.mjs"

const [returningPersonId, shotsDirectory] = process.argv.slice(2)
const baseUrl = "http://localhost:5174"
const randomUnknownId = "7f3c9a52-1d44-4b8e-9a60-0c2b5e8d1f77"

async function apiJson(path, personId) {
  const response = await fetch(`${baseUrl}/api${path}`, { headers: { "X-Person-Id": personId } })
  return response.json()
}

async function createEmptyPerson() {
  const response = await fetch(`${baseUrl}/api/people`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ first_name: "Empty", last_name: "Profile Check", preferred_name: "Empty", level: "beginner", genres: ["portrait"] }),
  })
  return (await response.json()).person_id
}

const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true })
const results = []

// Open `path` in a fresh browser that already holds `storage`, and record what the person sees.
async function visit(caseName, { storage, path, waitMs = 2500 }) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  await context.addInitScript((entries) => {
    for (const [key, value] of Object.entries(entries)) window.localStorage.setItem(key, value)
  }, storage)
  const page = await context.newPage()
  const problems = collectProblems(page)
  await page.goto(`${baseUrl}${path}`, { waitUntil: "networkidle" }).catch(() => {})
  await page.waitForTimeout(waitMs)
  const screen = await describeScreen(page)
  const heading = await page.locator("h1, h2").first().innerText({ timeout: 1000 }).catch(() => null)
  await page.screenshot({ path: `${shotsDirectory}/returning_${caseName}.png` })
  const saysNoPlansMatch = (await page.locator("body").innerText()).includes("No plans match")
  const result = { case: caseName, requested: path, finalPath: new URL(page.url()).pathname, heading, ...screen, saysNoPlansMatch, problems: problems.length }
  results.push(result)
  console.log(JSON.stringify(result))
  await context.close()
}

const plans = await apiJson("/plans", returningPersonId)
const aPlanId = plans[0].plan_id
const emptyPersonId = await createEmptyPerson()

await visit("profile_was_deleted", { storage: { selectedPersonId: randomUnknownId }, path: "/plans" })
await visit("profile_id_is_garbage", { storage: { selectedPersonId: "not-a-uuid" }, path: "/plans" })
await visit("returning_person_plans_page", { storage: { selectedPersonId: returningPersonId }, path: "/plans" })
await visit("returning_person_contacts", { storage: { selectedPersonId: returningPersonId }, path: "/contacts" })
await visit("open_session_no_longer_exists", { storage: { selectedPersonId: returningPersonId, "open-session": JSON.stringify({ sessionId: randomUnknownId }) }, path: "/plans" })
await visit("plan_last_session_no_longer_exists", { storage: { selectedPersonId: returningPersonId, [`plan-last-session:${aPlanId}`]: randomUnknownId, "open-session": JSON.stringify({ sessionId: randomUnknownId }) }, path: `/plans/${aPlanId}` })
await visit("open_session_value_is_garbage", { storage: { selectedPersonId: returningPersonId, "open-session": "{not json" }, path: "/plans" })
await visit("old_bookmark_plan_deleted", { storage: { selectedPersonId: returningPersonId }, path: `/plans/${randomUnknownId}` })
await visit("old_bookmark_tab_removed", { storage: { selectedPersonId: returningPersonId }, path: `/plans/${aPlanId}/old-tab-name` })
for (const [name, path] of [["plans", "/plans"], ["gear", "/gear"], ["contacts", "/contacts"], ["settings_personal", "/settings/personal"], ["settings_agent", "/settings/agent"], ["settings_appearance", "/settings/appearance"]]) {
  await visit(`empty_profile_${name}`, { storage: { selectedPersonId: emptyPersonId }, path })
}

await browser.close()
console.log("\nSUMMARY (cases that need a look)")
for (const result of results) {
  const flags = []
  if (result.visibleTextLength === 0) flags.push("BLANK PAGE")
  if (result.problems > 0) flags.push(`${result.problems} console/network problems`)
  if (result.hasBusyIndicator) flags.push("busy indicator still showing after 2.5 s")
  if (result.case === "returning_person_plans_page" && result.saysNoPlansMatch) {
    flags.push(`the plans page says "No plans match the filters" although the account holds ${plans.length} plans: the person is not told their plans are hidden`)
  }
  if (flags.length > 0) console.log(`${result.case}: ${flags.join(", ")} (landed on ${result.finalPath})`)
}
