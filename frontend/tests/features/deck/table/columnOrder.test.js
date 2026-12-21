import { describe, it, expect } from 'vitest'

import { moveColumn, readColumnList, toggleColumn } from '../../../../src/features/deck/table/columnOrder.js'

const ALL = ['a', 'b', 'c', 'd']

describe('the list of columns a choice keeps', () => {
  it('is read as it was named, each column once and only the ones the table has; what is not a list is "the first columns"', () => {
    expect(readColumnList(['c', 'x', 'a', 'c'], ALL)).toEqual(['c', 'a'])
    expect(readColumnList([], ALL)).toEqual([])
    expect(readColumnList(null, ALL)).toBeNull()
    expect(readColumnList('a', ALL)).toBeNull()
  })

  it('puts a column checked now last, leaves one that is there where it is, and takes one out wherever it stands', () => {
    expect(toggleColumn(['b', 'a'], 'c', true)).toEqual(['b', 'a', 'c'])
    expect(toggleColumn(['b', 'a'], 'a', true)).toEqual(['b', 'a'])
    expect(toggleColumn(['b', 'a', 'c'], 'a', false)).toEqual(['b', 'c'])
  })

  it('moves a drawn column to the place of another drawn one, down after it and up before it', () => {
    expect(moveColumn(['a', 'b', 'c'], ['a', 'b', 'c'], 0, 1)).toEqual(['b', 'a', 'c'])
    expect(moveColumn(['a', 'b', 'c'], ['a', 'b', 'c'], 2, 1)).toEqual(['a', 'c', 'b'])
    expect(moveColumn(['a', 'b', 'c'], ['a', 'b', 'c'], 1, 1)).toEqual(['a', 'b', 'c'])
  })

  it('moves over the places of the drawn columns only: a column that is not drawn stays with the one it stood by', () => {
    // `x` is in the list but not drawn (the row kind or a heading has it): `a` goes down past `b`, not past `x`
    expect(moveColumn(['a', 'x', 'b', 'c'], ['a', 'b', 'c'], 0, 1)).toEqual(['x', 'b', 'a', 'c'])
    expect(moveColumn(['a', 'b', 'x', 'c'], ['a', 'b', 'c'], 2, 1)).toEqual(['a', 'c', 'b', 'x'])
  })
})
