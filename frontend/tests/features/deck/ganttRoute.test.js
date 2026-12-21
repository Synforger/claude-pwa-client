import { describe, it, expect } from 'vitest'
import { BADGE_RADIUS_PX, HEAD_LENGTH_PX, LEAD_PX, STUB_PX, linkRoute } from '../../../src/features/deck/ganttRoute.js'

const SIZE = { dayWidth: 10, rowHeight: 28 }
const link = (extra) => ({ key: 'k', fromAt: 1, toAt: 3, fromDay: 5, toDay: 20, broken: false, ...extra })

describe('the path of a line of dependence', () => {
  it('goes out of the end of the first bar, down at the gap before the waiting bar, and into its start from the side', () => {
    const { points, head } = linkRoute(link(), SIZE)
    // the first bar ends at the right edge of day 5 (x = 60); the waiting bar starts at x = 200; rows 1 and 3 have their middles at y = 42 and 98
    expect(points).toEqual([[60, 42], [200 - LEAD_PX, 42], [200 - LEAD_PX, 98], [200 - HEAD_LENGTH_PX, 98]])
    expect(head[0]).toEqual([200, 98])
    expect(head.map(([x]) => x)).toEqual([200, 200 - HEAD_LENGTH_PX, 200 - HEAD_LENGTH_PX])
  })

  it('goes up when the waiting row stands above the first', () => {
    const { points } = linkRoute(link({ fromAt: 3, toAt: 1 }), SIZE)
    expect(points.map(([, y]) => y)).toEqual([98, 98, 42, 42])
  })

  it('keeps its vertical stretch outside both bars: at the right of the first bar\'s end and at the left of the waiting bar\'s start', () => {
    const { points } = linkRoute(link(), SIZE)
    const verticalX = points[1][0]
    expect(verticalX).toBeGreaterThanOrEqual(60 + STUB_PX)
    expect(verticalX).toBeLessThan(200)
  })

  it('goes round when there is no room for the stub and the gap: out by the stub, along the line between the rows, then beside the waiting bar', () => {
    const { points } = linkRoute(link({ fromDay: 12, toDay: 10, toAt: 2 }), SIZE)
    // the first bar ends at x = 130, the waiting bar starts at x = 100; the line between rows 1 and 2 is at y = 56
    expect(points).toEqual([[130, 42], [130 + STUB_PX, 42], [130 + STUB_PX, 56], [100 - LEAD_PX, 56], [100 - LEAD_PX, 70], [100 - HEAD_LENGTH_PX, 70]])
  })

  it('goes round on the upper side when the waiting row stands above', () => {
    const { points } = linkRoute(link({ fromDay: 12, toDay: 10, fromAt: 2, toAt: 1 }), SIZE)
    expect(points[2][1]).toBe(2 * 28)
  })

  it('has a badge at the waiting row, left of the line, only when the line is broken', () => {
    expect(linkRoute(link(), SIZE).badge).toBeNull()
    const { badge } = linkRoute(link({ broken: true }), SIZE)
    expect(badge).toEqual({ x: 200 - LEAD_PX - BADGE_RADIUS_PX - 3, y: 98 })
  })

  it('keeps the badge whole inside the layer when the waiting bar starts at its left edge', () => {
    const { badge } = linkRoute(link({ broken: true, toDay: 0, fromDay: -3 }), SIZE)
    expect(badge.x - BADGE_RADIUS_PX).toBeGreaterThanOrEqual(0)
  })

  it('follows the width of a day', () => {
    const { points } = linkRoute(link(), { dayWidth: 20, rowHeight: 28 })
    expect(points[0][0]).toBe(120)
    expect(points[3][0]).toBe(400 - HEAD_LENGTH_PX)
  })
})

describe('the gap between two boxes of rows', () => {
  it('lowers a row by the gap of each box above its own, so a line into a row of the next box ends in that row', () => {
    const { points } = linkRoute(link({ fromAt: 1, toAt: 3, fromGroup: 0, toGroup: 1 }), { ...SIZE, gapHeight: 12 })
    expect(points.map(([, y]) => y)).toEqual([42, 42, 110, 110])
  })

  it('is none when the size names none or the link carries no box, as before', () => {
    expect(linkRoute(link({ fromGroup: 1, toGroup: 2 }), SIZE).points).toEqual(linkRoute(link(), SIZE).points)
    expect(linkRoute(link(), { ...SIZE, gapHeight: 12 }).points).toEqual(linkRoute(link(), SIZE).points)
  })
})
