// What the 7-day outlook band says of each account, worked out from `GET /deck/operator/outlook`. No screen, no request.
//
// An account has `planned_open` (what the rows due in its window and not done yet are estimated at), `actual` (what the same rows
// have cost) and `remaining_pct` (what is left of the window), with `over` true when the first is more than the last. A figure in
// % is there only when the account's yardstick is known; the dollars and the hours are always there.

/** @typedef {import('../../../../contracts/_generated/http-endpoints.ts').GetDeckOperatorOutlookResponse['accounts'][number]} Account */

const TEN = 10

const pad = (number) => String(number).padStart(2, '0')

/** `12/16 18:00` (the device's time) for an ISO time, or null when there is none. */
export function resetLabel(iso) {
  if (!iso) return null
  const time = new Date(iso)
  if (Number.isNaN(time.getTime())) return null
  return `${time.getMonth() + 1}/${time.getDate()} ${pad(time.getHours())}:${pad(time.getMinutes())}`
}

/** A figure with a decimal below ten and whole above: `4.2`, `18`. */
const short = (number) => (Math.abs(number) < TEN ? String(Number(number.toFixed(1))) : String(Math.round(number)))

export const formatPct = (pct) => `${short(pct)}%`
export const formatUsd = (usd) => `$${short(usd)}`
export const formatHours = (hours) => `${short(hours)}h`

/** `4.2% ($76 · 12h)`, or `$76 · 12h` when the account has no yardstick (no figure in %). */
export function describeFigures(block) {
  const usd = (block?.head_usd || 0) + (block?.children_usd || 0)
  const dollarsAndHours = `${formatUsd(usd)} · ${formatHours(block?.hours || 0)}`
  return typeof block?.pct === 'number' ? `${formatPct(block.pct)} (${dollarsAndHours})` : dollarsAndHours
}

/**
 * The cells of one account's card.
 * @param {Account} account
 * @returns {{ name: string, reset: string | null, planned: string, actual: string, remaining: string | null, over: boolean }}
 */
export function accountCells(account) {
  return {
    name: account.account,
    reset: resetLabel(account.window_end),
    planned: describeFigures(account.planned_open),
    actual: describeFigures(account.actual),
    remaining: typeof account.remaining_pct === 'number' ? formatPct(account.remaining_pct) : null,
    over: account.over === true,
  }
}
