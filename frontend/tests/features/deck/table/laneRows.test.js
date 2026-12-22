import { describe, it, expect } from 'vitest'
import { headingDepth, laneRowsOf, laneWidthPx } from '../../../../src/features/deck/table/laneRows.js'

const line = (id) => ({ type: 'line', id })
const heading = (id, group, nodes) => ({ type: 'heading', id, group, nodes })
const TREE = [
  heading('m1', 'milestone', [heading('p1', 'project', [line('a'), line('b')]), line('c')]),
  heading('m2', 'milestone', [line('d')]),
]
const shapeOf = (rows) => rows.map(({ node, lanes }) => `${node.id}:${lanes.map((lane) => `${lane.group[0]}${lane.start ? '[' : ''}${lane.end ? ']' : ''}`).join(',')}`)

describe('the lanes of a table', () => {
  it('are as many as the headings stand inside each other at the deepest, and take no width where there is no heading', () => {
    expect(headingDepth(TREE)).toBe(2)
    expect(headingDepth([line('a')])).toBe(0)
    expect(laneWidthPx(0)).toBe(0)
    expect(laneWidthPx(2)).toBeGreaterThan(laneWidthPx(1))
  })

  it('run from a heading to the last line under it, the outermost heading at the left, and a heading with no lines under it is its own line', () => {
    expect(shapeOf(laneRowsOf(TREE, new Set()))).toEqual([
      'm1:m[', 'p1:m,p[', 'a:m,p', 'b:m,p]', 'c:m]', 'm2:m[', 'd:m]',
    ])
  })

  it('end a lane at the heading itself when the heading is folded, and leave out the lines under it', () => {
    expect(shapeOf(laneRowsOf(TREE, new Set(['m1'])))).toEqual(['m1:m[]', 'm2:m[', 'd:m]'])
  })
})
