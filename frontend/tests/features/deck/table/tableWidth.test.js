// From which width of its frame a table stands in columns (`columnsSwitchPx`): where the frame holds the title at its least and the columns of a fixed width, and never from under 640 px; the columns that share what is left (the places) go sideways beyond it.
// A frame that holds less shows each row as a card, so the title is as wide as the frame, not at its least (220 px, a long one in six lines) with the fixed columns sideways out of sight.
import { describe, expect, it } from 'vitest'
import { COLUMNS_FROM_PX, columnsSwitchPx, fixedColumnsFromPx, TURN_COLUMN_WIDTH } from '../../../../src/features/deck/table/tableWidth.js'

const FEW = ['assignee', 'due']
const FACTS = ['assignee', 'due', 'deadline', 'state', 'progress', 'marks']
const PLACES = ['theme', 'milestone', 'project']
const NAME_LEAST_PX = 220

describe('the width from which a table stands in columns', () => {
  it('is 640 px for a table whose title and fixed columns need less', () => {
    expect(fixedColumnsFromPx(FEW)).toBeLessThan(COLUMNS_FROM_PX)
    expect(columnsSwitchPx(1, [fixedColumnsFromPx(FEW)])).toBe(COLUMNS_FROM_PX)
    expect(columnsSwitchPx(1, [])).toBe(COLUMNS_FROM_PX)
  })

  it('is what the title at its least and the fixed columns need when that is more: from 640 to there the rows are cards, not a title squeezed to 220 px beside columns out of sight', () => {
    expect(fixedColumnsFromPx(FACTS)).toBeGreaterThan(COLUMNS_FROM_PX)
    expect(columnsSwitchPx(1, [fixedColumnsFromPx(FACTS)])).toBe(fixedColumnsFromPx(FACTS))
  })

  it('does not count the columns that share what is left: the places go sideways inside the frame as before', () => {
    expect(fixedColumnsFromPx([...PLACES, ...FACTS])).toBe(fixedColumnsFromPx(FACTS))
    expect(fixedColumnsFromPx(PLACES)).toBeLessThan(COLUMNS_FROM_PX)
  })

  it('is the width of the widest of the tables a screen draws', () => {
    expect(columnsSwitchPx(1, [fixedColumnsFromPx(FEW), fixedColumnsFromPx(FACTS), fixedColumnsFromPx(['assignee'])])).toBe(fixedColumnsFromPx(FACTS))
  })

  it('counts the lanes of the headings and the narrower words of your turn', () => {
    expect(fixedColumnsFromPx(FACTS, undefined, 2)).toBeGreaterThan(fixedColumnsFromPx(FACTS))
    expect(fixedColumnsFromPx(['assignee', 'state', 'due', 'deadline'], TURN_COLUMN_WIDTH)).toBeLessThan(fixedColumnsFromPx(['assignee', 'state', 'due', 'deadline']))
  })

  it('follows the zoom: drawn smaller, the same frame holds a wider row, so the cards turn into columns in a narrower frame', () => {
    const need = fixedColumnsFromPx(FACTS)
    expect(columnsSwitchPx(0.5, [need])).toBe(need * 0.5)
    expect(columnsSwitchPx(1.25, [need])).toBe(need * 1.25)
    expect(columnsSwitchPx(0.5)).toBe(COLUMNS_FROM_PX * 0.5)
  })

  it('leaves the title at least its own least next to the fixed columns at the frame it switches at, and a long title more than a card squeezed beside them', () => {
    for (const columns of [FEW, FACTS]) {
      const frame = columnsSwitchPx(1, [fixedColumnsFromPx(columns)])
      const beside = fixedColumnsFromPx(columns) - NAME_LEAST_PX
      expect(frame - beside).toBeGreaterThanOrEqual(NAME_LEAST_PX)
    }
  })
})
