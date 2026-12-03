import { isSupportedCountry, type Country } from "react-phone-number-input"

// The country whose flag the phone field shows before the person picks one,
// guessed from the browser's language tag, such as `en-GB` or `fr`. A tag with
// a region (`en-GB`) names its country directly. A tag without one (`fr`) gets
// the region that language is most often spoken in, which `Intl.Locale.maximize`
// looks up, so `fr` becomes France. It is only a starting point: the person
// can pick any other flag, and a number that is already stored shows its own.
// A tag that cannot be read, or whose country the phone library does not know,
// gives `undefined`, and the field then shows a globe until a country is picked.
export function phoneCountryOfLanguage(languageTag: string): Country | undefined {
  let regionCode: string | undefined
  try {
    regionCode = new Intl.Locale(languageTag).maximize().region
  } catch {
    return undefined
  }
  if (regionCode === undefined || !isSupportedCountry(regionCode)) {
    return undefined
  }
  return regionCode
}
