import { describe, it, expect } from 'vitest'
import { orderPlaces } from '../../../../src/features/deck/table/placeOrder.js'

const place = (id, title, due = null, deadline = null) => ({ id, title, due, deadline })
const PLACES = [place(1, 'Zeta', '2026-12-30'), place(2, 'Alpha'), place(3, 'Mid', '2026-12-20'), place(4, 'Beta', null, '2026-12-10')]

describe('the order of the boxes of a cell', () => {
  it('is by name, or by the nearest day first with the rows that have no day last (a deadline counts as the day), a tie by name', () => {
    expect(orderPlaces(PLACES, 'name').map((item) => item.title)).toEqual(['Alpha', 'Beta', 'Mid', 'Zeta'])
    expect(orderPlaces(PLACES, 'day').map((item) => item.title)).toEqual(['Beta', 'Mid', 'Zeta', 'Alpha'])
  })

  it('leaves the list it was given as it was, and a cell of one box as it is', () => {
    const list = [...PLACES]
    orderPlaces(list, 'name')
    expect(list).toEqual(PLACES)
    expect(orderPlaces([PLACES[0]], 'day')).toEqual([PLACES[0]])
  })
})
