import type { TemperatureUnit } from "../../api/types.ts"
import { temperatureUnitSymbolOf } from "../../units/measurementUnits.ts"

type WeatherChartLegendProps = {
  temperatureUnit: TemperatureUnit
}

// The key above the weather graph: which line is the temperature, the cloud
// cover, and the chance of rain. The plan screen and the PDF both draw it.
export function WeatherChartLegend({ temperatureUnit }: WeatherChartLegendProps) {
  return (
    <div className="mb-3 flex items-center gap-5 text-label-lg font-medium">
      <span className="flex items-center gap-2 text-primary">
        <span className="inline-block h-0.5 w-3 bg-primary" />
        Temperature ({temperatureUnitSymbolOf(temperatureUnit)})
      </span>
      <span className="flex items-center gap-2 text-info">
        <span className="inline-block h-0.5 w-3 border-t-2 border-dashed border-info" />
        Cloud cover (%)
      </span>
      <span className="flex items-center gap-2 text-chart-precipitation">
        <span className="inline-block h-0.5 w-3 border-t-2 border-dotted border-chart-precipitation" />
        Chance of rain (%)
      </span>
    </div>
  )
}
