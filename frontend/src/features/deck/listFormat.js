// How the list writes a day, a sum of % of the 7-day window and hours. No screen, no request.

const PCT_DIGITS = 2
const HOUR_DIGITS = 2

/** `12/13` for a day of the year `today` is in, the whole `YYYY-MM-DD` for any other year. */
export function dayText(date, today) {
  if (!date) return ''
  const [year, month, day] = date.split('-')
  return today && today.startsWith(`${year}-`) ? `${Number(month)}/${Number(day)}` : `${year}/${Number(month)}/${Number(day)}`
}

/** `0.30%`, `12.00%`: the share of the 7-day window of an account, always with two decimals. */
export const pctText = (pct) => `${pct.toFixed(PCT_DIGITS)}%`

/** `6h`, `1.5h`. */
export const hoursText = (hours) => `${Number(hours.toFixed(HOUR_DIGITS))}h`

/** The figures of a sum as one text: the %, then the hours when there are any (`0.30% · 6h`). */
export function figuresText({ pct, hours }) {
  return hours > 0 ? `${pctText(pct)} · ${hoursText(hours)}` : pctText(pct)
}
