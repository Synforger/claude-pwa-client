// @vitest-environment jsdom
import { describe, it, expect, afterEach } from 'vitest'
import { render, screen, fireEvent, cleanup, act } from '@testing-library/react'
import OrderToggle from '../../../src/features/deck/OrderToggle.jsx'
import { FIRST_ORDER, inListOrder, resetListOrder, turnListOrder, useListOrder } from '../../../src/features/deck/listOrderState.js'

function Probe({ list }) {
  const order = useListOrder(list)
  return <span data-testid="order">{order}</span>
}
const t = (key) => key

describe('the order of a list of times', () => {
  afterEach(() => { cleanup(); act(() => resetListOrder()) })

  it('starts each list at its own end: the records and the pages newest first, the proposals oldest first', () => {
    expect(FIRST_ORDER).toEqual({ sheet_notes: 'newest', sheet_record: 'newest', page_timeline: 'newest', page_questions: 'newest', proposals: 'oldest' })
  })

  it('turns one list round without touching the others, and turns it back', () => {
    render(<><Probe list="page_timeline" /><OrderToggle list="sheet_record" t={t} /></>)
    expect(screen.getByTestId('order').textContent).toBe('newest')
    act(() => turnListOrder('page_timeline'))
    expect(screen.getByTestId('order').textContent).toBe('oldest')
    expect(screen.getByTestId('deck-order-toggle').dataset.order).toBe('newest')
    fireEvent.click(screen.getByTestId('deck-order-toggle'))
    expect(screen.getByTestId('deck-order-toggle').dataset.order).toBe('oldest')
    act(() => turnListOrder('page_timeline'))
    expect(screen.getByTestId('order').textContent).toBe('newest')
  })

  it('gives the entries as they stand when the order is the end they stand at, and turned round when it is the other', () => {
    expect(inListOrder([1, 2, 3], 'newest', 'newest')).toEqual([1, 2, 3])
    expect(inListOrder([1, 2, 3], 'oldest', 'newest')).toEqual([3, 2, 1])
  })
})
