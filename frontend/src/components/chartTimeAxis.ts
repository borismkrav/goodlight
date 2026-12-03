// The clock ticks under a chart's time axis. The sun chart and the weather
// chart both call this, so their ticks fall on the same minutes and line up
// when the two are stacked.

const TIME_TICK_MINUTES_SHORT_RANGE = 30
const TIME_TICK_MINUTES_LONG_RANGE = 60
const SHORT_RANGE_LIMIT_HOURS = 4.5
const MILLISECONDS_PER_MINUTE = 60_000

// Every half hour for a chart up to 4.5 hours long, every hour for a longer
// one, starting at the first tick at or after the chart's start.
export function timeTickMillisecondsBetween({
  chartStartMilliseconds,
  chartEndMilliseconds,
}: {
  chartStartMilliseconds: number
  chartEndMilliseconds: number
}): number[] {
  const chartHours = (chartEndMilliseconds - chartStartMilliseconds) / (60 * MILLISECONDS_PER_MINUTE)
  const tickMinutes = chartHours <= SHORT_RANGE_LIMIT_HOURS ? TIME_TICK_MINUTES_SHORT_RANGE : TIME_TICK_MINUTES_LONG_RANGE
  const tickMilliseconds = tickMinutes * MILLISECONDS_PER_MINUTE
  const timeTicks: number[] = []
  for (
    let tickTime = Math.ceil(chartStartMilliseconds / tickMilliseconds) * tickMilliseconds;
    tickTime <= chartEndMilliseconds;
    tickTime += tickMilliseconds
  ) {
    timeTicks.push(tickTime)
  }
  return timeTicks
}
