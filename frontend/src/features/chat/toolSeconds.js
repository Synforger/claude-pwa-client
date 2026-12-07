// The seconds one tool call took, for the tool's line in a reply. Pure: the caller passes the clock.
//
// A call starts at the timestamp of the record row that holds its tool_use and ends at the timestamp of the row that
// holds its tool_result, so a reply read back from the record shows the same seconds as one that came live.

const MS_PER_SECOND = 1000
const SECONDS_PER_MINUTE = 60
const SECONDS_PER_HOUR = 3600
// Below this a call shows tenths of a second.
const TENTHS_BELOW_MS = 10 * MS_PER_SECOND

function twoDigits(value) {
  return String(value).padStart(2, '0')
}

/**
 * `1.2s` under 10 seconds, `12s` under a minute, `3m05s` under an hour, `1h02m` beyond. The value is cut down, never
 * rounded up, so a count that ticks never shows a unit before it has passed. `null` for a value that is not a time.
 */
export function formatToolSeconds(ms) {
  if (typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0) return null
  if (ms < TENTHS_BELOW_MS) return `${(Math.floor(ms / 100) / 10).toFixed(1)}s`
  const seconds = Math.floor(ms / MS_PER_SECOND)
  if (seconds < SECONDS_PER_MINUTE) return `${seconds}s`
  const hours = Math.floor(seconds / SECONDS_PER_HOUR)
  const minutes = Math.floor((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE)
  if (hours > 0) return `${hours}h${twoDigits(minutes)}m`
  return `${minutes}m${twoDigits(seconds % SECONDS_PER_MINUTE)}s`
}

/**
 * How long a call took: from its start to the end of its result, or to `nowMs` while `running` and it has no result
 * yet. `null` when the record gave a time to neither end, when a call without a result is not running (cut off), or
 * when the two times run backwards. Nothing is filled in for those.
 */
export function toolElapsedMs(tool, nowMs, running) {
  const startedMs = tool?.ts
  if (typeof startedMs !== 'number') return null
  let endedMs
  if (tool.result) endedMs = tool.result.ts
  else if (running) endedMs = nowMs
  if (typeof endedMs !== 'number') return null
  const elapsedMs = endedMs - startedMs
  return elapsedMs >= 0 ? elapsedMs : null
}
