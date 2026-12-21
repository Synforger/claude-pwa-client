// Counting days between two `YYYY-MM-DD` days, for "3 days to go" and "2 days after the due day". No screen, no request. Used by `PageHead.jsx` and `MilestoneProjects.jsx`.

const DAY_MS = 24 * 60 * 60 * 1000

/** How many days `to` is after `from` (negative when before), null when either cannot be read. */
export function daysBetween(from, to) {
  const start = Date.parse(`${from}T00:00:00Z`)
  const end = Date.parse(`${to}T00:00:00Z`)
  return Number.isNaN(start) || Number.isNaN(end) ? null : Math.round((end - start) / DAY_MS)
}
