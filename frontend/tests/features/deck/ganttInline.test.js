import { describe, it, expect } from 'vitest'
import { placeBar, spanOf } from '../../../src/features/deck/ganttBar.js'
import { inlinePlace, leastPx, textPx, wantedPx, wordsScale } from '../../../src/features/deck/ganttInline.js'
import { rangeOf } from '../../../src/features/deck/ganttRange.js'
import { TODAY, row } from './sampleBoard.js'

// The quarter: 91 days of 8 px at the least, today at the 7th place; the last place is 90.
const range = rangeOf(TODAY, 'quarter')
const dayOf = (offset) => new Date(Date.parse(`${TODAY}T00:00:00Z`) + offset * 86_400_000).toISOString().slice(0, 10)
/** A row of the gantt with the days `start` to `due` (offsets from today) and the title `title`. */
const rowOf = (title, start, due) => {
  const item = row(1, 'task', null, 1, title, { start_planned: dayOf(start), due: dayOf(due) })
  const span = spanOf(item)
  return { item, span, bar: placeBar(span, range) }
}

describe('the room a title wants beside its bar', () => {
  it('counts a full-width character whole and the others as a narrower one', () => {
    expect(textPx('依存')).toBe(24)
    expect(textPx('ab')).toBe(13)
  })

  it('is the chrome and the words, to the width a title is cut at, with the tag after them', () => {
    expect(wantedPx('依存', '')).toBe(70 + 24)
    expect(wantedPx('一'.repeat(40), '')).toBe(70 + 144)
    expect(wantedPx('依存', '期限 12/18')).toBeGreaterThan(wantedPx('依存', ''))
  })

  it('is least at the words a title may be cut down to, and never more than wanted', () => {
    expect(leastPx('一'.repeat(40), '')).toBe(70 + 80)
    expect(leastPx('依存', '')).toBe(wantedPx('依存', ''))
  })
})

describe('where the title of a row stands among the days', () => {
  it('is after a bar in the left half, at its last day', () => {
    expect(inlinePlace(rowOf('Both days', -3, 9), range, '')).toMatchObject({ side: 'after', at: 16, edge: null })
  })

  it('is before a bar in the right half when the columns before it hold the title', () => {
    expect(inlinePlace(rowOf('Far right', 60, 60), range, '期限 2027/2/18')).toMatchObject({ side: 'before', at: 67 })
  })

  it('goes to the other side when the one it would take has too little room', () => {
    // a bar from the 10th place to the 60th is in the right half, so the title would go before it, where 10 places (80 px) are too few; the 30 places after it hold it
    expect(inlinePlace(rowOf('A long bar', 3, 53), range, '')).toMatchObject({ side: 'after', at: 60 })
    // the same bar at the left of the left half has the room after it, as it would take first
    expect(inlinePlace(rowOf('A bar at the left', -7, 20), range, '')).toMatchObject({ side: 'after', at: 27 })
  })

  it('is on the bar when neither side has the room a title may be cut down to', () => {
    // from the day before today to 80 days on: 1 place before it, 2 after it
    expect(inlinePlace(rowOf('Runs across', -6, 83), range, '')).toMatchObject({ side: 'over', from: 1, to: 90, at: 1 })
    // a bar that runs past both edges of the days
    expect(inlinePlace(rowOf('Past both edges', -30, 120), range, '')).toMatchObject({ side: 'over', from: 0, to: 90 })
  })

  it('does not set a title after its bar where the first screen does not show it', () => {
    // a bar from the 7th place to the 40th is in the left half, so the title would go after it, from 330 px on: beyond a view 390 px wide (the least seen is 120 px)
    const place = (viewPx) => inlinePlace(rowOf('A bar in the left half', 0, 33), range, '', viewPx)
    expect(place(0)).toMatchObject({ side: 'after', at: 40 })
    expect(place(390)).toMatchObject({ side: 'over', from: 7, to: 40 })
    // with room before the bar, the title goes there: it is held at the right edge of what is seen
    expect(inlinePlace(rowOf('A bar with room before it', 23, 33), range, '', 390)).toMatchObject({ side: 'before', at: 30 })
    // a view as wide as the days shows the place after the bar
    expect(inlinePlace(rowOf('A bar in the left half', 0, 33), range, '', 728)).toMatchObject({ side: 'after', at: 40 })
  })

  it('follows the zoom: the days are drawn narrower and the words smaller, so a zoomed-out view has the room for a title in fewer columns', () => {
    // at zoom 1 a bar from the 7th to the 34th place leaves 56 places (448 px) after it, enough for a title with a tag; at zoom .5 the days are 4 px and the words half: 224 px for 140 px
    const place = (zoom) => inlinePlace(rowOf('A bar of a month', 0, 27), range, '期限 12/18', 0, zoom)
    expect(place(1)).toMatchObject({ side: 'after', at: 34 })
    expect(place(.5)).toMatchObject({ side: 'after', at: 34 })
    // a bar that leaves 20 places: 160 px at zoom 1 is too few for a long title with a tag, and 320 px at zoom 2 is not enough for words twice as big
    const long = (zoom) => inlinePlace(rowOf('A bar near the right edge of the days', 40, 63), range, '開始 12/26・期限なし', 0, zoom)
    expect(long(1).side).not.toBe('after')
    expect(long(2).side).not.toBe('after')
    // the words stop shrinking at half the size: below that a zoom does not make a title fit in fewer pixels
    expect(wantedPx('A title', '', .1)).toBe(wantedPx('A title', '', .5))
    expect(wordsScale(2)).toBe(2)
  })

  it('keeps the title of a short bar beside it, cut by the edge, instead of putting the title on the bar to hide it', () => {
    // a bar of 8 days (the 15th to the 22nd place) at zoom 1.25: 80 px, with 150 px of room before it, and after it 236 px from the left: the title would be seen 154 px, of 187 it wants at the least
    const short = rowOf('依存で待つ B (間に合う)', 8, 15)
    expect(inlinePlace(short, range, '', 390, 1.25)).toMatchObject({ side: 'after', at: 22 })
    // a bar that is long enough to carry the title, 600 px, carries it
    expect(inlinePlace(rowOf('依存で待つ B (間に合う)', -6, 70), range, '', 390, 1.25)).toMatchObject({ side: 'over' })
  })

  it('never has a title run past the days: the columns of a side are held by the least width of a day', () => {
    for (let start = -7; start <= 80; start += 3) {
      for (let length = 0; length <= 60; length += 6) {
        const place = inlinePlace(rowOf('A title of some length', start, start + length), range, '開始 12/26・期限なし')
        if (place.side === 'after') expect((range.days.length - 1 - place.at) * range.dayPx).toBeGreaterThanOrEqual(leastPx('A title of some length', '開始 12/26・期限なし'))
        if (place.side === 'before') expect(place.at * range.dayPx).toBeGreaterThanOrEqual(leastPx('A title of some length', '開始 12/26・期限なし'))
      }
    }
  })

  it('stands a row wholly outside the days beside its arrow, a row with no bar at today\'s line', () => {
    expect(inlinePlace(rowOf('Gone', -40, -20), range, '')).toMatchObject({ side: 'after', at: 0, edge: 'before' })
    expect(inlinePlace(rowOf('Ahead', 100, 130), range, '')).toMatchObject({ side: 'before', at: 90, edge: 'after' })
    expect(inlinePlace({ bar: null, item: { title: 'No days' } }, range, '日付なし')).toMatchObject({ side: 'after', at: range.todayAt, edge: null })
  })
})
