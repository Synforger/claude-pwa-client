// A tab's ⋯ menu that opens upward past the top of the list opens downward instead and is scrolled into view; one that
// fits, upward or downward, is left as it is. The layout is faked: the test has no screen.
import { describe, it, expect } from 'vitest'
import { keepMenuInReach } from '../../../src/features/session-drawer/keepMenuInReach.js'

const HEIGHT = 600

/** A list from y 100 to 700, and a menu whose ⋯ button's row spans `rowTop` to `rowTop + 40`. */
function screen({ rowTop, flipUp, scrollTop = 0 }) {
  const classes = new Set(flipUp ? ['flip-up'] : [])
  const list = { scrollTop, getBoundingClientRect: () => ({ top: 100, bottom: 700 }) }
  const menu = {
    classList: { contains: (c) => classes.has(c), remove: (c) => classes.delete(c) },
    closest: () => list,
    getBoundingClientRect: () => {
      const top = classes.has('flip-up') ? rowTop - HEIGHT : rowTop + 40
      return { top, bottom: top + HEIGHT }
    },
  }
  return { list, menu, upward: () => classes.has('flip-up') }
}

describe('keepMenuInReach', () => {
  it('opens a menu downward when it would pass the top of the list, and scrolls to its end', () => {
    const { list, menu, upward } = screen({ rowTop: 600, flipUp: true })
    keepMenuInReach(menu)
    expect(upward()).toBe(false)
    expect(list.scrollTop).toBe(600 + 40 + HEIGHT - 700)
  })

  it('leaves a menu upward when it fits above, also when it fits only by scrolling up', () => {
    for (const at of [{ rowTop: 700 }, { rowTop: 600, scrollTop: 200 }]) {
      const { list, menu, upward } = screen({ ...at, flipUp: true })
      keepMenuInReach(menu)
      expect(upward()).toBe(true)
      expect(list.scrollTop).toBe(at.scrollTop ?? 0)
    }
  })

  it('does nothing to a menu that opens downward, and nothing when the menu closes', () => {
    const { list, menu } = screen({ rowTop: 600, flipUp: false })
    keepMenuInReach(menu)
    keepMenuInReach(null)
    expect(list.scrollTop).toBe(0)
  })
})
