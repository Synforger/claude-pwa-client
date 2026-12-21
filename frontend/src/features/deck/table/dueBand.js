// The band of the due day a row stands in when the table heads its rows by the due day: late, today, within a week, later, none. A closed row has no day to come, so it stands in none. No screen, no request.

import { isClosed } from '../boardData.js'
import { daysBetween } from '../ganttRange.js'

/** The bands from the one that needs the eye first. */
export const DUE_BANDS = ['late', 'today', 'week', 'later', 'none']
const WEEK_DAYS = 7

/** @param {{ due?: string | null, deadline?: string | null, state: string }} item @param {string | null} today the day on this machine */
export function dueBandOf(item, today) {
  const day = item.deadline || item.due
  if (!day || !today || isClosed(item)) return 'none'
  const days = daysBetween(today, day)
  if (days < 0) return 'late'
  if (days === 0) return 'today'
  return days <= WEEK_DAYS ? 'week' : 'later'
}
