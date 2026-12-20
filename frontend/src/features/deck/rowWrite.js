// The two writes the operator makes from the list: closing a goal (done, or cancelled with a reason) and moving a deadline (a day and whom it was
// promised to) or taking it off. What a typed value must be before it is sent, and what a refusal of the backend says. No screen, no request.

export const CLOSE_DONE = 'done'
export const CLOSE_CANCELLED = 'cancelled'
export const CLOSE_CHOICES = [CLOSE_DONE, CLOSE_CANCELLED]

const DAY = /^\d{4}-\d{2}-\d{2}$/

/**
 * The state move a goal's closing makes, or null while what it needs is not typed: a cancel needs its reason, a done carries none.
 * @param {{ to: string, reason: string }} typed
 * @returns {{ to: string, reason?: string } | null}
 */
export function closeRequest({ to, reason }) {
  if (to === CLOSE_DONE) return { to }
  const words = reason.trim()
  return to === CLOSE_CANCELLED && words ? { to, reason: words } : null
}

/**
 * The fields a deadline's move writes, or null while the day is not a day or nobody is named: a deadline is a promise, so it is kept with whom it was
 * promised to.
 * @param {{ deadline: string, who: string }} typed
 * @returns {{ deadline: string, deadline_with: string } | null}
 */
export function deadlineRequest({ deadline, who }) {
  const person = who.trim()
  return DAY.test(deadline) && person ? { deadline, deadline_with: person } : null
}

/** The fields that take a deadline off (the person it was promised to goes with it). */
export const DEADLINE_OFF = { deadline: null, deadline_with: null }

/**
 * The codes a failed write came back with: what the backend refused for (`deck_refused`), else the code of the failure itself.
 * @param {{ code?: string, codes?: string[] } | undefined} error
 * @returns {string[]}
 */
export function failureCodes(error) {
  return error?.code === 'deck_refused' && error.codes?.length > 0 ? error.codes : [error?.code || 'unknown']
}
