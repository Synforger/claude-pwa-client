import { describe, it, expect, beforeEach, vi } from 'vitest'
import { ZOOM_KEY, ZOOM_MAX, ZOOM_MIN, ZOOM_SCREENS, clampZoom, detailOf, fitZoom, readZoom, stepZoom, writeZoom, zoomPercent } from '../../../src/features/deck/zoomState.js'
import { ganttFitRatios, gapPxOf, rowPxOf } from '../../../src/features/deck/ganttZoom.js'

const makeStorage = () => {
  const kept = new Map()
  return { getItem: (key) => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, String(value)), removeItem: (key) => kept.delete(key), clear: () => kept.clear() }
}

beforeEach(() => vi.stubGlobal('localStorage', makeStorage()))

describe('how far a screen zooms', () => {
  it('goes from a twentieth to four times for the screens that are drawn small and large, and from 100% up for the month, which is the whole month in one screen already', () => {
    expect(ZOOM_SCREENS).toEqual(['turn', 'proposals', 'today', 'week', 'month', 'table', 'tree', 'gantt', 'kanban', 'page', 'sheet'])
    expect(clampZoom('week', 0.001)).toBe(ZOOM_MIN)
    expect(clampZoom('gantt', 100)).toBe(ZOOM_MAX)
    expect(clampZoom('month', 0.3)).toBe(1)
    expect(clampZoom('month', 2)).toBe(2)
    expect(clampZoom('kanban', Number.NaN)).toBe(1)
  })

  it('steps by a quarter in a button, and one press out undoes one press in', () => {
    expect(stepZoom('week', 1, 1)).toBe(1.25)
    expect(stepZoom('week', 1.25, -1)).toBe(1)
    expect(stepZoom('week', 0.8, 1)).toBe(1)
    expect(stepZoom('week', ZOOM_MAX, 1)).toBe(ZOOM_MAX)
    expect(stepZoom('month', 1, -1)).toBe(1)
  })

  it('is named in whole percent', () => {
    expect(zoomPercent(1)).toBe('100%')
    expect(zoomPercent(0.3333)).toBe('33%')
  })
})

describe('fit', () => {
  it('is the smallest of the ratios of room over need, and never above 1 (a thing that already fits is not drawn larger)', () => {
    expect(fitZoom('week', [0.5, 0.25])).toBe(0.25)
    expect(fitZoom('week', [3, 2])).toBe(1)
    expect(fitZoom('week', [])).toBe(1)
    expect(fitZoom('week', [Number.NaN, 0.4])).toBe(0.4)
  })

  it('is held inside the range of the screen', () => {
    expect(fitZoom('week', [0.001])).toBe(ZOOM_MIN)
    expect(fitZoom('month', [0.4])).toBe(1)
  })
})

describe('how much a zoom draws', () => {
  it('is all of it from 70% up, the words cut short and the small marks left out down to 35%, and colours and shapes with no words under that', () => {
    expect(detailOf(1)).toBe('full')
    expect(detailOf(0.7)).toBe('full')
    expect(detailOf(0.69)).toBe('compact')
    expect(detailOf(0.35)).toBe('compact')
    expect(detailOf(0.34)).toBe('dots')
  })
})

describe('what a device keeps', () => {
  it('is a zoom for each screen, and 1 is not kept (a screen starts at it)', () => {
    expect(readZoom('week')).toBe(1)
    writeZoom('week', 0.5)
    writeZoom('gantt', 2)
    expect(readZoom('week')).toBe(0.5)
    expect(readZoom('gantt')).toBe(2)
    expect(readZoom('kanban')).toBe(1)
    writeZoom('week', 1)
    expect(JSON.parse(localStorage.getItem(ZOOM_KEY))).toEqual({ gantt: 2 })
  })

  it('brings a value out of the range into it, and starts from 1 at a value that is not a number or a store that is broken', () => {
    localStorage.setItem(ZOOM_KEY, JSON.stringify({ week: 99, month: 0.2, gantt: 'big' }))
    expect(readZoom('week')).toBe(ZOOM_MAX)
    expect(readZoom('month')).toBe(1)
    expect(readZoom('gantt')).toBe(1)
    localStorage.setItem(ZOOM_KEY, '{broken')
    expect(readZoom('week')).toBe(1)
  })
})

describe('the gantt', () => {
  it('draws a row 28 px high at 1, and never under 6 px', () => {
    expect(rowPxOf(1)).toBe(28)
    expect(rowPxOf(0.5)).toBe(14)
    expect(rowPxOf(0.05)).toBe(6)
    expect(rowPxOf(2)).toBe(56)
  })

  it('draws the gap between two boxes of rows 12 px high at 1, and never under 2 px', () => {
    expect(gapPxOf(1)).toBe(12)
    expect(gapPxOf(0.5)).toBe(6)
    expect(gapPxOf(0.05)).toBe(2)
  })

  it('counts the gaps between boxes in the height the rows need', () => {
    const [, down] = ganttFitRatios({ width: 500, height: 300, days: 91, dayPx: 8, titlePx: 268, rows: 9, gaps: 2 })
    expect(down).toBeCloseTo(300 / (24 + 9 * 28 + 2 * 12), 5)
  })

  it('tells the room over the need along the days (the title column and the days) and down the rows (the axis and the rows)', () => {
    const [along, down] = ganttFitRatios({ width: 500, height: 300, days: 91, dayPx: 8, titlePx: 268, rows: 9 })
    expect(along).toBeCloseTo(500 / (268 + 91 * 8), 5)
    expect(down).toBeCloseTo(300 / (24 + 9 * 28), 5)
    // a screen with no title column (a narrow one) needs only the days
    expect(ganttFitRatios({ width: 400, height: 300, days: 91, dayPx: 8, titlePx: 0, rows: 9 })[0]).toBeCloseTo(400 / 728, 5)
  })
})
