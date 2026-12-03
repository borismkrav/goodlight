import { useEffect, useState } from "react"
import { ApiError, errorText, isRequestCancelled } from "../api/apiClient.ts"
import { getWeatherChart } from "../api/planClient.ts"
import type { WeatherChart } from "../api/types.ts"

// Set when the shoot is further away than the forecast reaches.
export type ForecastOpening = {
  // The date the forecast opens, as "YYYY-MM-DD".
  availableOn: string
  // The server's own sentence about the horizon, so the screen never repeats
  // the number of days itself.
  detail: string
}

type WeatherChartResult = {
  weatherChart: WeatherChart | null
  forecastOpening: ForecastOpening | null
  errorMessage: string | null
  isLoading: boolean
}

type FinishedRead = {
  // Which request this result answers, so a result for an older plan or an
  // older schedule is never taken for the current one.
  requestKey: string
  weatherChart: WeatherChart | null
  forecastOpening: ForecastOpening | null
  errorMessage: string | null
}

// The 409 the server sends for a shoot that is too far away has an
// `available_on` date. Any other failure is an ordinary error.
export function forecastOpeningFrom(error: unknown): ForecastOpening | null {
  if (!(error instanceof ApiError) || error.statusCode !== 409) {
    return null
  }
  const responseBody = error.responseBody
  if (typeof responseBody === "object" && responseBody !== null && "available_on" in responseBody) {
    const availableOn = responseBody.available_on
    if (typeof availableOn === "string") {
      return { availableOn, detail: error.message }
    }
  }
  return null
}

// Reads the weather chart for a plan. Like `useSunChart`, it reads again each
// time `refreshKey` changes, and `isLoading` is true from that change until the
// answer arrives. A failed read leaves no chart, so the screen never shows a
// forecast for a place the plan no longer has.
export function useWeatherChart(planId: string, refreshKey: string): WeatherChartResult {
  const requestKey = `${planId}:${refreshKey}`
  const [finishedRead, setFinishedRead] = useState<FinishedRead | null>(null)

  useEffect(() => {
    const abortController = new AbortController()
    getWeatherChart(planId, abortController.signal)
      .then((weatherChart) => {
        setFinishedRead({ requestKey, weatherChart, forecastOpening: null, errorMessage: null })
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        setFinishedRead({
          requestKey,
          weatherChart: null,
          forecastOpening: forecastOpeningFrom(error),
          errorMessage: errorText(error, "The weather forecast could not be loaded."),
        })
      })
    return () => {
      abortController.abort()
    }
  }, [planId, requestKey])

  if (finishedRead === null || finishedRead.requestKey !== requestKey) {
    return { weatherChart: null, forecastOpening: null, errorMessage: null, isLoading: true }
  }
  return {
    weatherChart: finishedRead.weatherChart,
    forecastOpening: finishedRead.forecastOpening,
    errorMessage: finishedRead.errorMessage,
    isLoading: false,
  }
}
