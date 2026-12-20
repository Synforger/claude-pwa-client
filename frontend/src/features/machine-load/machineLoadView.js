// What the machine's load band shows, from the answer of `GET /machine-load`. A pure function: it reads no clock,
// no store and no network, so the band's rules are tested here and the component only draws the result.

// The states the band is shown in; under the line (`under`) and without a fresh file (`unknown`) it shows nothing
export const BAND_STATES = ['narrow', 'stop']
// The bundles the band names at most
export const BAND_BUNDLE_COUNT = 3

const SECONDS_PER_MINUTE = 60
const MINUTES_PER_HOUR = 60

// A number written with one decimal, or null when there is none to write
function oneDecimal(value) {
  return typeof value === 'number' && Number.isFinite(value) ? value.toFixed(1) : null
}

// The machine's CPU in cores, the sum the line is measured against; null when the answer lacks either part.
function machineCpu(answer) {
  const parts = [answer.tab_load, answer.outside_load]
  return parts.every((part) => typeof part === 'number' && Number.isFinite(part)) ? parts[0] + parts[1] : null
}

// The age of a bundle as whole minutes and hours, or null when the watch did not know it
function ageOf(seconds) {
  if (typeof seconds !== 'number' || !Number.isFinite(seconds) || seconds < 0) return null
  const minutes = Math.floor(seconds / SECONDS_PER_MINUTE)
  return { hours: Math.floor(minutes / MINUTES_PER_HOUR), minutes: minutes % MINUTES_PER_HOUR }
}

// One bundle as the band names it: its owner (a tab's name, or a program outside the tabs), its CPU% and its age
function bundleOf(bundle) {
  return {
    isOutside: bundle.outside === true,
    name: bundle.name || bundle.tab || '?',
    cpuPercent: typeof bundle.cpu_percent === 'number' ? Math.round(bundle.cpu_percent) : null,
    age: ageOf(bundle.age_seconds),
  }
}

/**
 * The band for an answer of `GET /machine-load`, or null when nothing is to be shown.
 * The band: { state, cpu, line, bundles: [{ isOutside, name, cpuPercent, age: { hours, minutes } | null }] },
 * where `cpu` is the machine's CPU in cores (the tabs' own and outside the tabs, the measure the line is drawn on) and
 * `cpu` and `line` are written with one decimal and are null when the answer has none.
 */
export function machineLoadBand(answer) {
  if (!answer || !BAND_STATES.includes(answer.state)) return null
  const top = Array.isArray(answer.top) ? answer.top : []
  return {
    state: answer.state,
    cpu: oneDecimal(machineCpu(answer)),
    line: oneDecimal(answer.line),
    bundles: top.slice(0, BAND_BUNDLE_COUNT).map(bundleOf),
  }
}
