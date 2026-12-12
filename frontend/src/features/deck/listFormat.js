// How the list writes a day, a sum of dollars and hours. No screen, no request.

const CENT_DIGITS = 2

/** `12/13` for a day of the year `today` is in, the whole `YYYY-MM-DD` for any other year. */
export function dayText(date, today) {
  if (!date) return ''
  const [year, month, day] = date.split('-')
  return today && today.startsWith(`${year}-`) ? `${Number(month)}/${Number(day)}` : `${year}/${Number(month)}/${Number(day)}`
}

/** `$12`, `$12.5`: the dollars with the cents that are there. */
export const usdText = (usd) => `$${Number(usd.toFixed(CENT_DIGITS))}`

/** `6h`, `1.5h`. */
export const hoursText = (hours) => `${Number(hours.toFixed(CENT_DIGITS))}h`

/** The figures of a sum as one text: the dollars, then the hours when there are any (`$12 · 6h`). */
export function figuresText({ usd, hours }) {
  return hours > 0 ? `${usdText(usd)} · ${hoursText(hours)}` : usdText(usd)
}
