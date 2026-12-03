import type { DistanceUnit, WeatherChartPoint } from "../../api/types.ts"
import { ReadoutTile } from "../ReadoutTile.tsx"
import { formatVisibility, formatWindDirection, formatWindSpeed, visibilityLabelOf } from "./weatherMath.ts"

type WeatherReadoutTilesProps = {
  // The forecast point the numbers are read from.
  weatherPoint: WeatherChartPoint
  distanceUnit: DistanceUnit
}

// The wind and visibility tiles under the weather graph, for one forecast
// point. The plan screen shows the point under the marker, and the PDF shows
// the point in the middle of the shoot window.
export function WeatherReadoutTiles({ weatherPoint, distanceUnit }: WeatherReadoutTilesProps) {
  const gustsLabel =
    weatherPoint.wind_gusts_kmh === null
      ? null
      : `gusts ${formatWindSpeed({ speedKilometersPerHour: weatherPoint.wind_gusts_kmh, distanceUnit })}`
  const windDetail = [formatWindDirection(weatherPoint.wind_direction_degrees), gustsLabel]
    .filter((detailPart) => detailPart !== null)
    .join(" · ")

  return (
    <>
      <ReadoutTile
        iconName="air"
        label="Wind"
        value={formatWindSpeed({ speedKilometersPerHour: weatherPoint.wind_speed_kmh, distanceUnit })}
        detail={windDetail}
      />
      <ReadoutTile
        iconName="visibility"
        label="Visibility"
        value={formatVisibility({ visibilityMeters: weatherPoint.visibility_meters, distanceUnit })}
        detail={visibilityLabelOf(weatherPoint.visibility_meters)}
      />
    </>
  )
}
