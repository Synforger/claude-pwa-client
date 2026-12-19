// The sentence for a machine of the other side that gave no picture of its Deck. No screen and no request.

const CLOCK = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/

/** `03:12` in this device's own time from the time the tailnet last saw the machine; empty when the text is not a time. */
export function clockText(stamp) {
  const moment = typeof stamp === 'string' && CLOCK.test(stamp) ? new Date(stamp) : null
  if (!moment || Number.isNaN(moment.getTime())) return ''
  return `${String(moment.getHours()).padStart(2, '0')}:${String(moment.getMinutes()).padStart(2, '0')}`
}

/**
 * @param {string} machine
 * @param {{ reason: string, last_seen: string | null }} why `asleep` (off the tailnet), `backend_stopped` (on it, no answer) or `not_given`
 * @param {(key: string, values?: object) => string} t
 */
export function peerDownText(machine, why, t) {
  if (why.reason === 'asleep') {
    const time = clockText(why.last_seen)
    return time ? t('deck.peer_asleep', { machine, time }) : t('deck.peer_asleep_unknown', { machine })
  }
  if (why.reason === 'not_given') return t('deck.peer_not_given', { machine })
  return t('deck.peer_backend_stopped', { machine })
}
