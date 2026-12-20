import { describe, it, expect, beforeEach, vi } from 'vitest'
import { fitKanbanZoom, NARROW_BOARD_VIEWS } from '../../../src/features/deck/kanbanZoom.js'
import { ZOOM_MIN, clampZoom } from '../../../src/features/deck/zoomState.js'

// A kanban whose board has the size a function of the zoom gives (the way words run on over the width a zoom leaves them: not in line with the zoom). Only what the fit reads is made:
// the pane with its view, scroller, board and bar, the zoom as the CSS variable on the pane, and `set` that puts a zoom on the screen at once.
const VIEW_HEIGHT = 600
const BAR_HEIGHT = 100
const FRAME_WIDTH = 1000
const ROOM = VIEW_HEIGHT - BAR_HEIGHT
const TOLERANCE_PX = 2

function makeKanban({ boardHeightAt, contentWidthAt = () => 0, paneWidth = FRAME_WIDTH, startZoom = null }) {
  const vars = new Map(startZoom ? [['--deck-zoom', String(startZoom)]] : [])
  const zoomNow = () => Number(vars.get('--deck-zoom')) || 1
  const style = { getPropertyValue: (name) => vars.get(name) ?? '', setProperty: (name, value) => vars.set(name, value) }
  const view = { clientHeight: VIEW_HEIGHT, scrollTop: 0, dataset: {}, getBoundingClientRect: () => ({ top: 0 }), get scrollHeight() { return Math.max(VIEW_HEIGHT, BAR_HEIGHT + boardHeightAt(zoomNow())) } }
  const board = { getBoundingClientRect: () => ({ height: boardHeightAt(zoomNow()) }) }
  const scroller = { clientWidth: FRAME_WIDTH, get scrollWidth() { return Math.max(FRAME_WIDTH, contentWidthAt(zoomNow())) } }
  const parts = { '.deck-kanban-board': board, '.deck-kanban-scroll': scroller, '.deck-kanban-bar': { offsetHeight: BAR_HEIGHT } }
  const pane = { style, clientWidth: paneWidth, closest: () => view, querySelector: (selector) => parts[selector] ?? null, getBoundingClientRect: () => ({ top: 0 }) }
  const set = (next) => style.setProperty('--deck-zoom', String(clampZoom('kanban', next)))
  const overflow = () => Math.max(scroller.scrollWidth - scroller.clientWidth, view.scrollHeight - view.clientHeight)
  return { pane, view, set, zoomNow, overflow }
}

beforeEach(() => vi.stubGlobal('getComputedStyle', () => ({ rowGap: '0px', paddingBottom: '0px' })))

describe('fit of the kanban', () => {
  it('puts the largest zoom at which the board stands whole in the view when its height is not in line with the zoom', () => {
    // the height follows the square of the zoom (the words run on over a narrower card and the cards grow in both ways): it is the room at a half
    const kanban = makeKanban({ boardHeightAt: (zoom) => ROOM * (zoom / 0.5) ** 2, startZoom: 0.25 })
    fitKanbanZoom(kanban.pane, kanban.set)
    expect(kanban.overflow()).toBeLessThanOrEqual(TOLERANCE_PX)
    expect(kanban.zoomNow()).toBeGreaterThan(0.495)
    expect(kanban.zoomNow()).toBeLessThanOrEqual(0.5)
    expect(kanban.view.dataset.zoomFit).toBeUndefined()
  })

  it('keeps the width of the scroller inside its frame too, not the height alone', () => {
    const kanban = makeKanban({ boardHeightAt: (zoom) => 100 * zoom, contentWidthAt: (zoom) => 2000 * zoom })
    fitKanbanZoom(kanban.pane, kanban.set)
    expect(kanban.overflow()).toBeLessThanOrEqual(TOLERANCE_PX)
    expect(kanban.zoomNow()).toBeGreaterThan(0.495)
    expect(kanban.zoomNow()).toBeLessThanOrEqual(0.5)
  })

  it('stops at the lowest zoom and says so with data-zoom-fit="short" when even that does not hold the board, and takes the mark away once a board fits', () => {
    const kanban = makeKanban({ boardHeightAt: (zoom) => 400 + 8000 * zoom })
    fitKanbanZoom(kanban.pane, kanban.set)
    expect(kanban.zoomNow()).toBe(ZOOM_MIN)
    expect(kanban.view.dataset.zoomFit).toBe('short')
    const lighter = makeKanban({ boardHeightAt: (zoom) => 400 * zoom })
    lighter.view.dataset.zoomFit = 'short'
    fitKanbanZoom(lighter.pane, lighter.set)
    expect(lighter.view.dataset.zoomFit).toBeUndefined()
  })

  it('measures the board at the zoom it leaves: what it leaves is a zoom at which the board fits', () => {
    // a height that jumps where a line of words breaks: no zoom between the two sides of the jump fits
    const kanban = makeKanban({ boardHeightAt: (zoom) => (zoom > 0.37 ? 900 : 300 * (zoom / 0.37)) })
    fitKanbanZoom(kanban.pane, kanban.set)
    expect(kanban.overflow()).toBeLessThanOrEqual(TOLERANCE_PX)
    expect(kanban.zoomNow()).toBeLessThanOrEqual(0.37)
    expect(kanban.zoomNow()).toBeGreaterThan(0.36)
  })

  it('does not draw a board that fits already larger than 100%', () => {
    const kanban = makeKanban({ boardHeightAt: (zoom) => 50 * zoom, startZoom: 0.3 })
    fitKanbanZoom(kanban.pane, kanban.set)
    expect(kanban.zoomNow()).toBe(1)
  })

  it('draws a board in a narrow view at most as wide as the view, whatever room it has', () => {
    const kanban = makeKanban({ boardHeightAt: (zoom) => 50 * zoom, paneWidth: 390 })
    fitKanbanZoom(kanban.pane, kanban.set)
    expect(kanban.zoomNow()).toBeCloseTo(1 / NARROW_BOARD_VIEWS, 2)
  })
})
