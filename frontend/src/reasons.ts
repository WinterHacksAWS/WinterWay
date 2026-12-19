// Plain words for the API's "why is this missing" codes. An unknown code is shown as it is.
const WHY: Record<string, string> = {
  PROVIDER_VALUE_MISSING: "the provider sent no value",
  NOT_PROVIDED_BY_MODEL: "the weather model does not provide it",
  MISSING_HOUR: "the forecast hour is missing",
  OUTSIDE_DATA_COVERAGE: "outside the weather forecast",
  WEATHER_NOT_FRESH: "the weather forecast is out of date",
  TERRAIN_SAMPLES_INVALID: "the terrain samples can't be used",
  SOLAR_CALCULATION_UNAVAILABLE: "the sun's position could not be calculated",
  SOURCE_UNAVAILABLE: "the source is not available",
  NO_DAYLIGHT: "there is no daylight",
  NO_SAMPLE_IN_DAYLIGHT: "no road sample is in daylight",
  NOT_IMPLEMENTED: "not calculated yet",
  NO_RULES_CONFIGURED: "no exposure rules exist",
  NO_RULE_COULD_BE_EVALUATED: "no exposure rule could be checked",
};
const WHAT: Record<string, string> = {
  temperature_2m: "air temperature", dew_point_2m: "dew point", precipitation: "precipitation", snowfall: "snowfall",
  shade_fraction: "shade", recent_shade_fraction: "recent shade",
};

/** "MISSING_HOUR:temperature_2m" reads "air temperature: the forecast hour is missing". */
export function reasonText(code: string): string {
  const [why, what] = code.split(":") as [string, string?];
  const words = WHY[why] ?? why;
  return what ? `${WHAT[what] ?? what}: ${words}` : words;
}
