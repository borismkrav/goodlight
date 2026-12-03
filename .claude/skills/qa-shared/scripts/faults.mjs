// Helpers that make the app's requests fail, hang or slow down inside ONE browser page, so a tester can see
// what the app does when something goes wrong. Nothing here touches the server or other testers' browsers.
//
// Usage: cp faults.mjs into <WORK>/pw/ and, from a script in <WORK>/pw/<archetype>/, write
//   import { failRequests, goOffline, throttleNetwork, collectProblems } from "../faults.mjs"
//
// Every function takes the Playwright `page` (or its `context`) you already have.

/**
 * Make matching requests fail in one of several ways, for the next `times` requests (default: all until stopped).
 *
 * mode:
 *   "abort"   the connection is refused, as when the API is down.
 *   "status"  the API answers with `status` (default 500) and a JSON `detail`.
 *   "hang"    nothing comes back for `delayMs`, then the request times out.
 *   "slow"    the real answer arrives after `delayMs`.
 *   "garbage" status 200 with a body that is not JSON (an HTML error page).
 *   "empty"   status 200 with an empty body.
 *
 * url is a Playwright glob such as "**\/api/plans/*\/notes**". method limits it to "GET", "POST", "PUT", "PATCH" or "DELETE".
 * Returns { hits(), stop() }: hits() counts the requests that were faulted, stop() lets requests through again.
 */
export async function failRequests(page, { url = "**/api/**", method = null, mode = "abort", times = Infinity, delayMs = 0, status = 500 } = {}) {
  let faultedCount = 0
  const handler = async (route) => {
    const isOtherMethod = method !== null && route.request().method() !== method
    if (isOtherMethod || faultedCount >= times) return route.continue()
    faultedCount += 1
    if (mode === "abort") return route.abort("connectionrefused")
    if (mode === "status") return route.fulfill({ status, contentType: "application/json", body: JSON.stringify({ detail: `Injected ${status}` }) })
    if (mode === "garbage") return route.fulfill({ status: 200, contentType: "text/html", body: "<html><body>502 Bad Gateway</body></html>" })
    if (mode === "empty") return route.fulfill({ status: 200, contentType: "application/json", body: "" })
    await new Promise((resolve) => setTimeout(resolve, delayMs))
    if (mode === "hang") return route.abort("timedout")
    return route.continue()
  }
  await page.route(url, handler)
  return { hits: () => faultedCount, stop: () => page.unroute(url, handler) }
}

/** Cut the network for this browser context. Call `goOnline(context)` to restore it. */
export async function goOffline(context) {
  await context.setOffline(true)
}

/** Restore the network after `goOffline`. */
export async function goOnline(context) {
  await context.setOffline(false)
}

/**
 * Slow the page's network with Chrome's own throttling.
 * preset: "slow3g" (400 kbit/s, 400 ms), "fast3g" (1.6 Mbit/s, 150 ms) or "none" to remove it.
 */
export async function throttleNetwork(page, preset) {
  const presets = {
    slow3g: { latency: 400, downloadThroughput: (400 * 1024) / 8, uploadThroughput: (400 * 1024) / 8 },
    fast3g: { latency: 150, downloadThroughput: (1600 * 1024) / 8, uploadThroughput: (750 * 1024) / 8 },
    none: { latency: 0, downloadThroughput: -1, uploadThroughput: -1 },
  }
  const session = await page.context().newCDPSession(page)
  await session.send("Network.enable")
  await session.send("Network.emulateNetworkConditions", { offline: false, ...presets[preset] })
}

/**
 * Start recording what a user would be unhappy about: console errors, uncaught page errors and failed requests.
 * Returns an array that fills up as the page runs. Faults you injected yourself show up as failed requests, which is expected.
 */
export function collectProblems(page) {
  const problems = []
  page.on("console", (message) => message.type() === "error" && problems.push(`console: ${message.text().slice(0, 200)}`))
  page.on("pageerror", (error) => problems.push(`pageerror: ${error.message.slice(0, 200)}`))
  page.on("requestfailed", (request) => problems.push(`requestfailed: ${request.method()} ${request.url()} ${request.failure()?.errorText ?? ""}`))
  return problems
}

/**
 * Describe what the screen shows right now in a few numbers and one sentence, so a failed action can be judged without a screenshot.
 * Returns { visibleTextLength, errorSentence, hasBusyIndicator }:
 *   errorSentence      the first line containing a word like "error", "failed", "try again" or "offline", plus the line after it
 *                      (an icon's name such as "error" is often a line of its own, with the message on the next line), or null.
 *                      null after a fault usually means the app showed the user nothing.
 *   hasBusyIndicator   true when a spinner or "loading" text is still on screen (look for one that never goes away).
 */
export async function describeScreen(page) {
  return page.evaluate(() => {
    const text = document.body.innerText
    const lines = text.split("\n").map((line) => line.trim()).filter(Boolean)
    const errorLineIndex = lines.findIndex((line) => /error|failed|couldn.t|can.t|try again|something went wrong|unable|offline|not reach/i.test(line))
    const hasBusyIndicator = Boolean(document.querySelector('[aria-busy="true"], [role="progressbar"], .animate-spin')) || /loading/i.test(text)
    const errorSentence = errorLineIndex === -1 ? null : lines.slice(errorLineIndex, errorLineIndex + 2).join(" | ").slice(0, 200)
    return { visibleTextLength: text.length, errorSentence, hasBusyIndicator }
  })
}
