// Scripted server-failure checks. The testers cannot stop the servers (and must not, they share one API), so this runs
// ALONE, after every tester has handed back. It uses no AI and costs nothing.
//
// Usage (project root as the current folder, WORK set). Copy this file and faults.mjs into <WORK>/pw/ first, so that
// `playwright-core` resolves, then:
//   WORK=<scratchpad> node <WORK>/pw/server_faults.mjs <person_id> <shots_dir> <KIT_DIR>/scripts/api_control.sh
//
// Scenarios, each on a real server component. "Moves to another plan" means a client-side navigation with no page
// reload, which needs fresh data from the API (a tab of the plan already open does not, the page loads them up front):
//   A. api_frozen_while_browsing   The API process is frozen for 8 s while the user moves to another plan.
//   B. database_frozen             The Postgres container is frozen for 10 s. Does the API recover by itself afterwards?
//   C. api_restarted_page_open     The API is restarted while a plan page is open, then the user moves to another plan.
//   D. note_created_during_outage  "New note" is pressed while the API is frozen. Is the note created once, never twice?
//   E. slow_and_offline_network    Moves to another plan on a slow network, then offline, then back online.
//
// It prints one JSON line per scenario with what a user would have seen, then a summary. How to read it:
//   errorSentence null right after a fault   the user was told nothing.
//   visibleTextLength 0                      a blank page.
//   secondsToShowContent...                  seconds until the other plan's own data was on screen (null = never in the limit).
import { execFileSync } from "node:child_process"
import { chromium } from "playwright-core"
import { collectProblems, describeScreen, throttleNetwork } from "./faults.mjs"

const [personId, shotsDirectory, apiControlPath] = process.argv.slice(2)
const baseUrl = "http://localhost:5174"
const headers = { "X-Person-Id": personId }
const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds))
const runShell = (command, arguments_) => execFileSync(command, arguments_, { encoding: "utf8", env: process.env, stdio: ["ignore", "pipe", "pipe"] })
const apiControl = (action) => runShell(apiControlPath, [action])
const databaseControl = (action) => runShell("docker", [action, "goodlight_scratch_pg"])

// Whatever happens, never leave the shared servers frozen.
process.on("exit", () => {
  for (const restore of [() => apiControl("resume"), () => databaseControl("unpause")]) {
    try { restore() } catch { /* already running */ }
  }
})

async function apiGet(path, { timeoutMs = 10000 } = {}) {
  const startedAt = Date.now()
  try {
    const response = await fetch(`${baseUrl}/api${path}`, { headers, signal: AbortSignal.timeout(timeoutMs) })
    return { status: response.status, ms: Date.now() - startedAt, body: response.status === 200 ? await response.json() : null }
  } catch (error) {
    return { status: 0, ms: Date.now() - startedAt, body: null, error: error.name }
  }
}

async function secondsUntilApiAnswers({ limitSeconds = 60 } = {}) {
  const startedAt = Date.now()
  while ((Date.now() - startedAt) / 1000 < limitSeconds) {
    if ((await apiGet("/plans", { timeoutMs: 3000 })).status === 200) return (Date.now() - startedAt) / 1000
    await sleep(500)
  }
  return null
}

async function countFailuresInSequentialRequests(requestCount) {
  let failureCount = 0
  for (let i = 0; i < requestCount; i += 1) if ((await apiGet("/plans")).status !== 200) failureCount += 1
  return failureCount
}

// Two upcoming approved plans, each with its own data to look for on screen. A page counts as having loaded a plan
// when one of that plan's shot titles is visible: that text only comes from the API, unlike buttons such as "Add shot".
async function choosePlansUnderTest() {
  const plans = await apiGet("/plans")
  const today = new Date().toISOString().slice(0, 10)
  const upcomingApprovedPlans = plans.body.filter((plan) => plan.plan_status === "approved" && plan.shoot_schedule?.shoot_date > today)
  const candidates = []
  for (const plan of upcomingApprovedPlans) {
    const [shots, notes] = await Promise.all([apiGet(`/plans/${plan.plan_id}/shots`), apiGet(`/plans/${plan.plan_id}/notes`)])
    const acceptedShot = shots.body.shots.find((shot) => shot.shot_status === "accepted")
    const titledNote = notes.body.find((note) => note.title.trim() !== "")
    if (acceptedShot) candidates.push({ planId: plan.plan_id, shotTitle: acceptedShot.title.slice(0, 25), noteTitle: titledNote?.title ?? null })
    if (candidates.length === 2 && candidates[0].noteTitle !== null) break
  }
  if (candidates.length < 2 || candidates[0].noteTitle === null) throw new Error("Need two upcoming approved plans, the first with a titled note.")
  return { from: candidates[0], to: candidates[1] }
}

// Move the open page to another URL the way a link click does: through the app's router, with no reload.
async function moveWithinApp(page, path) {
  await page.evaluate((target) => {
    window.history.pushState({}, "", target)
    window.dispatchEvent(new PopStateEvent("popstate"))
  }, path)
}

async function secondsUntilTextShows(page, text, { limitSeconds = 10 } = {}) {
  const startedAt = Date.now()
  while ((Date.now() - startedAt) / 1000 < limitSeconds) {
    const bodyText = await page.locator("body").innerText().catch(() => "")
    if (bodyText.includes(text)) return (Date.now() - startedAt) / 1000
    await sleep(250)
  }
  return null
}

async function newPage(browser) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  await context.addInitScript((id) => localStorage.setItem("selectedPersonId", id), personId)
  const page = await context.newPage()
  return { context, page, problems: collectProblems(page) }
}

const results = []
async function scenario(name, run) {
  const startedAt = Date.now()
  try {
    const observations = await run()
    results.push({ scenario: name, seconds: Math.round((Date.now() - startedAt) / 1000), ...observations })
  } catch (error) {
    results.push({ scenario: name, scenarioCrashed: String(error).slice(0, 300) })
  } finally {
    try { apiControl("resume") } catch { /* not frozen */ }
    try { databaseControl("unpause") } catch { /* not frozen */ }
  }
  console.log(JSON.stringify(results.at(-1)))
}

const { from, to } = await choosePlansUnderTest()
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true })

await scenario("api_frozen_while_browsing", async () => {
  const { context, page, problems } = await newPage(browser)
  await page.goto(`${baseUrl}/plans/${from.planId}/shots`, { waitUntil: "networkidle" })
  apiControl("pause")
  await moveWithinApp(page, `/plans/${to.planId}/shots`)
  await page.waitForTimeout(8000)
  const duringFreeze = await describeScreen(page)
  await page.screenshot({ path: `${shotsDirectory}/fault_api_frozen.png` })
  apiControl("resume")
  const secondsToShowContent = await secondsUntilTextShows(page, to.shotTitle, { limitSeconds: 20 })
  await context.close()
  return { duringFreeze, secondsToShowContentAfterResume: secondsToShowContent, recoveredWithoutReload: secondsToShowContent !== null, consoleAndNetworkProblems: problems.length }
})

await scenario("database_frozen", async () => {
  const { context, page } = await newPage(browser)
  await page.goto(`${baseUrl}/plans/${from.planId}/shots`, { waitUntil: "networkidle" })
  databaseControl("pause")
  const apiDuringFreeze = await apiGet("/plans", { timeoutMs: 8000 })
  await page.goto(`${baseUrl}/plans/${to.planId}/shots`, { timeout: 8000 }).catch(() => {})
  await page.waitForTimeout(2000)
  const screenDuringFreeze = await describeScreen(page)
  await page.screenshot({ path: `${shotsDirectory}/fault_database_frozen.png` })
  databaseControl("unpause")
  const secondsToRecover = await secondsUntilApiAnswers()
  const failuresAfterRecovery = await countFailuresInSequentialRequests(30)
  await page.goto(`${baseUrl}/plans/${to.planId}/shots`, { waitUntil: "networkidle" })
  const secondsToShowContentAfterReload = await secondsUntilTextShows(page, to.shotTitle, { limitSeconds: 10 })
  await context.close()
  return {
    apiDuringFreeze: { status: apiDuringFreeze.status, ms: apiDuringFreeze.ms, error: apiDuringFreeze.error },
    screenDuringFreeze,
    secondsToRecover,
    failuresIn30RequestsAfterRecovery: failuresAfterRecovery,
    secondsToShowContentAfterReload,
  }
})

await scenario("api_restarted_page_open", async () => {
  const { context, page } = await newPage(browser)
  await page.goto(`${baseUrl}/plans/${from.planId}/shots`, { waitUntil: "networkidle" })
  apiControl("restart")
  await moveWithinApp(page, `/plans/${to.planId}/shots`)
  await page.waitForTimeout(4000)
  const afterRestart = await describeScreen(page)
  const secondsToShowContent = await secondsUntilTextShows(page, to.shotTitle, { limitSeconds: 10 })
  await context.close()
  return { afterRestart, secondsToShowContent, recoveredWithoutReload: secondsToShowContent !== null }
})

await scenario("note_created_during_outage", async () => {
  const { context, page } = await newPage(browser)
  await page.goto(`${baseUrl}/plans/${from.planId}/notes`, { waitUntil: "networkidle" })
  const notesBefore = (await apiGet(`/plans/${from.planId}/notes`)).body.length
  apiControl("pause")
  await page.getByRole("button", { name: /New note/ }).first().click({ timeout: 5000 }).catch(() => {})
  await page.waitForTimeout(6000)
  const duringFreeze = await describeScreen(page)
  await page.screenshot({ path: `${shotsDirectory}/fault_note_during_outage.png` })
  apiControl("resume")
  await page.waitForTimeout(6000)
  const afterResume = await describeScreen(page)
  const notesAfter = (await apiGet(`/plans/${from.planId}/notes`)).body.length
  await context.close()
  return { duringFreeze, afterResume, notesBefore, notesAfter, createdOnce: notesAfter - notesBefore === 1, createdNothing: notesAfter === notesBefore }
})

await scenario("slow_and_offline_network", async () => {
  const { context, page } = await newPage(browser)
  await page.goto(`${baseUrl}/plans/${from.planId}/shots`, { waitUntil: "networkidle" })
  // Throttle after the page has loaded. Throttling the first load would time the Vite dev server's hundreds of small
  // files, which says nothing about the real app. Moving to another plan only calls the API.
  await throttleNetwork(page, "slow3g")
  await moveWithinApp(page, `/plans/${to.planId}/shots`)
  const secondsToOtherPlanOnSlow3g = await secondsUntilTextShows(page, to.shotTitle, { limitSeconds: 30 })
  await throttleNetwork(page, "none")
  await context.setOffline(true)
  await moveWithinApp(page, `/plans/${from.planId}/shots`)
  await page.waitForTimeout(4000)
  const whileOffline = await describeScreen(page)
  await page.screenshot({ path: `${shotsDirectory}/fault_offline.png` })
  await context.setOffline(false)
  await moveWithinApp(page, `/plans/${to.planId}/shots`)
  const secondsToShowContentAfterOnline = await secondsUntilTextShows(page, to.shotTitle, { limitSeconds: 10 })
  await context.close()
  return { secondsToOtherPlanOnSlow3g, whileOffline, secondsToShowContentAfterOnline, recoveredWithoutReload: secondsToShowContentAfterOnline !== null }
})

await browser.close()
console.log("\nSUMMARY")
for (const result of results) {
  if (result.scenarioCrashed) {
    console.log(`${result.scenario}: CRASHED ${result.scenarioCrashed}`)
    continue
  }
  const screensAfterFault = [result.duringFreeze, result.screenDuringFreeze, result.whileOffline, result.afterRestart].filter(Boolean)
  const toldNothing = screensAfterFault.filter((screen) => screen.errorSentence === null).length
  const blankScreens = screensAfterFault.filter((screen) => screen.visibleTextLength === 0).length
  console.log(`${result.scenario}: recoveredWithoutReload=${result.recoveredWithoutReload ?? "n/a"}, screens with no error shown=${toldNothing}/${screensAfterFault.length}, blank screens=${blankScreens}`)
}
