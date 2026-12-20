// The ticks of a y axis and the x labels that fit without touching.
import { describe, it, expect } from 'vitest'
import { fittingLabels, formatTicks, niceTicks, textWidth } from '../../../../src/features/chat/figure/chartScale.js'

describe('niceTicks', () => {
  it('covers the data with round steps', () => {
    expect(niceTicks(3, 17)).toEqual([0, 5, 10, 15, 20])
    expect(niceTicks(0.1, 0.5)).toEqual([0.1, 0.2, 0.3, 0.4, 0.5])
    expect(niceTicks(-8, 6)).toEqual([-10, -5, 0, 5, 10])
  })

  it('follows the data instead of forcing zero in', () => {
    expect(niceTicks(1002, 1009)).toEqual([1002, 1004, 1006, 1008, 1010])
  })

  it('keeps the steps of large values apart', () => {
    expect(niceTicks(1_795_881_887_000, 1_795_881_888_000)).toEqual(
      [1_795_881_887_000, 1_795_881_887_250, 1_795_881_887_500, 1_795_881_887_750, 1_795_881_888_000])
  })

  it('gives a flat series room above and below', () => {
    expect(niceTicks(5, 5)).toEqual([4.5, 4.75, 5, 5.25, 5.5])
    const zero = niceTicks(0, 0)
    expect(zero[0]).toBeLessThan(0)
    expect(zero.at(-1)).toBeGreaterThan(0)
  })
})

describe('formatTicks', () => {
  it('writes large ticks short and percentages with their sign', () => {
    expect(formatTicks([0, 5000, 10000], false)).toEqual(['0', '5K', '10K'])
    expect(formatTicks([0, 2500], false)).toEqual(['0', '2,500'])
    expect(formatTicks([0, 50], true)).toEqual(['0%', '50%'])
    expect(formatTicks([10000, 10002], false)).toEqual(['10,000', '10,002'])
    expect(formatTicks([0, 2.5e-12], false)).toEqual(['0', '0.0000000000025'])
  })
})

describe('fittingLabels', () => {
  const labels = Array.from({ length: 30 }, (_, i) => `11-${String(i + 1).padStart(2, '0')}`)
  const xs = labels.map((_, i) => 30 + i * 10)

  it('keeps labels apart and inside the plot', () => {
    const kept = fittingLabels(xs, labels, 320)
    expect(kept.length).toBeGreaterThan(2)
    expect(kept.length).toBeLessThan(labels.length)
    kept.forEach(({ index, x }, i) => {
      const half = textWidth(labels[index]) / 2
      expect(x - half).toBeGreaterThanOrEqual(0)
      expect(x + half).toBeLessThanOrEqual(320)
      if (i > 0) expect(x - half).toBeGreaterThan(kept[i - 1].x + textWidth(labels[kept[i - 1].index]) / 2)
    })
  })

  it('counts full-width characters as wider', () => {
    expect(textWidth('週次')).toBeGreaterThan(textWidth('ab'))
  })
})
