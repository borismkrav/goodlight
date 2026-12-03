// Reads every person's plans through the API and prints the requests that fail. It uses no AI and no browser.
//
// Used by migration_upgrade_check.sh after a database holding old rows was upgraded: a column the upgrade did not fill,
// or a stored function that no longer fits an old row, shows up here as a 500 on a plain read.
//
// Usage: node upgraded_data_probe.mjs <api_base_url>      (for example http://localhost:8002/api)
// Output: one `UPGRADED-READ-FAILED <status> <person> <path>` line per failing request, then a summary line.
// A 409 on /shoot-day and /sun-chart is expected for a plan with no approved location, and is not reported.
const [apiBase] = process.argv.slice(2)
const plansPerPerson = 8
const planPaths = ["", "/shots", "/timeline", "/gear", "/notes", "/participants", "/shoot-day", "/sun-chart", "/references"]
const personPaths = ["/plans", "/gear/inventory", "/sessions", "/participants"]
let requestCount = 0
const failures = []

async function read(personId, path) {
  requestCount += 1
  const response = await fetch(`${apiBase}${path}`, { headers: { "X-Person-Id": personId } }).catch((error) => ({ status: `network error: ${error.message}`, ok: false }))
  const isExpectedConflict = response.status === 409 && (path.endsWith("/shoot-day") || path.endsWith("/sun-chart"))
  if (!response.ok && !isExpectedConflict) {
    failures.push({ status: response.status, personId, path })
    console.log(`UPGRADED-READ-FAILED ${response.status} ${personId} ${path}`)
    return null
  }
  return response.status === 200 ? response.json() : null
}

const people = await (await fetch(`${apiBase}/people`)).json()
for (const person of people) {
  for (const path of personPaths) await read(person.person_id, path)
  const plans = (await read(person.person_id, "/plans")) ?? []
  for (const plan of plans.slice(0, plansPerPerson)) {
    for (const suffix of planPaths) await read(person.person_id, `/plans/${plan.plan_id}${suffix}`)
  }
}
console.log(JSON.stringify({ summary: true, people: people.length, requests: requestCount, failed: failures.length }))
