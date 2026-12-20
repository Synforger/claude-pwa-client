// The arithmetic of a chart's axes: where the ticks go, how they read, and which x labels fit. Called by the charts.

const TICK_COUNT = 4                // aimed number of steps on the y axis
const NICE_STEPS = [1, 2, 2.5, 5, 10]
const COMPACT_FROM = 10_000         // ticks this large read as 10K, 20K, …
const COMPACT_STEPS = 1_000         // … while a step is at least the largest tick divided by this (= they stay apart)
const WIDE_CHAR_FROM = 0x2e80       // CJK and other full-width characters start here
const WIDE_CHAR_PX = 11             // width of one full-width character at the 11px axis font
const NARROW_CHAR_PX = 7            // width of a digit at the same size (= no tick is cut at the left edge)
const LABEL_GAP_PX = 8

export function textWidth(text) {
  let width = 0
  for (const ch of text) width += ch.codePointAt(0) >= WIDE_CHAR_FROM ? WIDE_CHAR_PX : NARROW_CHAR_PX
  return width
}

// Round ticks that cover min..max. The axis follows the data (= zero is not forced in).
export function niceTicks(min, max) {
  let low = min
  let high = max
  if (low === high) {
    const pad = Math.abs(low) / 10 || 1
    low -= pad
    high += pad
  }
  const rough = (high - low) / TICK_COUNT
  const power = 10 ** Math.floor(Math.log10(rough))
  const step = power * NICE_STEPS.find((nice) => nice * power >= rough)
  const round = (value) => Number(value.toPrecision(15))   // drops the noise of binary fractions only
  const ticks = []
  for (let i = Math.floor(round(low / step)); i <= Math.ceil(round(high / step)); i++) ticks.push(round(i * step))
  return ticks
}

export function formatTicks(ticks, percent) {
  const largest = Math.max(...ticks.map(Math.abs))
  const compact = largest >= COMPACT_FROM && ticks[1] - ticks[0] >= largest / COMPACT_STEPS
  const format = new Intl.NumberFormat('en-US', compact
    ? { notation: 'compact', maximumFractionDigits: 2 }
    : { maximumFractionDigits: 20 })
  return ticks.map((tick) => `${format.format(tick)}${percent ? '%' : ''}`)
}

// The x labels that can be written without touching each other, from the left: [{ index, x }], where `x` is the
// centre of the text, moved inwards so the text stays inside 0..width.
export function fittingLabels(positions, labels, width) {
  const kept = []
  let right = -Infinity
  labels.forEach((label, index) => {
    const half = textWidth(label) / 2
    const x = Math.min(Math.max(positions[index], half), Math.max(width - half, half))
    if (x - half < right + LABEL_GAP_PX) return
    kept.push({ index, x })
    right = x + half
  })
  return kept
}
