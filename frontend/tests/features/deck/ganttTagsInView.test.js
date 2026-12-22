// @vitest-environment jsdom
//
// The small tags of the gantt stay inside the frame that shows the chart: a tag that would run over the frame's right edge goes to the left of its shape, and one that would run under the frame's left edge to the right.
// jsdom has no layout, so the boxes are given to the elements.
import { describe, it, expect, afterEach } from 'vitest'
import { keepTagsInView } from '../../../src/features/deck/ganttTagsInView.js'

const FRAME = { left: 16, right: 374 }

/** A box with the given edges (`getBoundingClientRect`). */
const boxOf = (left, right) => ({ left, right, width: right - left, top: 0, bottom: 20, height: 20, x: left, y: 0 })

/** A frame with one row: a shape (a dot) and its tag on `side`, the tag and the shape standing at the given edges. */
function frameWith({ side, tag, shape }) {
  const scroller = document.createElement('div')
  scroller.getBoundingClientRect = () => boxOf(FRAME.left, FRAME.right)
  scroller.innerHTML = `<div class="deck-gantt-track"><span class="deck-gantt-bar"></span><span class="deck-gantt-tag deck-gantt-tag-${side}" data-side="${side}">Due 12/28</span></div>`
  scroller.querySelector('.deck-gantt-bar').getBoundingClientRect = () => boxOf(shape[0], shape[1])
  const tagNode = scroller.querySelector('.deck-gantt-tag')
  tagNode.getBoundingClientRect = () => boxOf(tag[0], tag[1])
  document.body.append(scroller)
  return { scroller, tagNode }
}

afterEach(() => { document.body.innerHTML = '' })

const FLIP = 'deck-gantt-tag-flip'
const SHIFT = '--tag-shift'

describe('the tags of the gantt in the frame', () => {
  it('leave a tag that is wholly in view where it is', () => {
    const { scroller, tagNode } = frameWith({ side: 'after', tag: [120, 184], shape: [108, 114] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(false)
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('')
  })

  it('put a tag that runs over the right edge on the left of its shape, and draw it in where its shape is itself out of view', () => {
    const { scroller, tagNode } = frameWith({ side: 'after', tag: [316, 395], shape: [399, 411] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(true)
    // on the left of the shape the tag stands at 314..393: 25 px past the frame's edge less the margin
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('-25px')
  })

  it('put a tag that runs over the right edge on the left of its shape, with no shift where the shape is in view', () => {
    const { scroller, tagNode } = frameWith({ side: 'after', tag: [320, 399], shape: [308, 314] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(true)
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('')
  })

  it('put a tag that runs under the left edge on the right of its shape', () => {
    const { scroller, tagNode } = frameWith({ side: 'before', tag: [-20, 44], shape: [50, 58] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(true)
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('')
  })

  it('draw a tag on the right of a shape that is out of view at the left in, away from the shape', () => {
    const { scroller, tagNode } = frameWith({ side: 'after', tag: [10, 74], shape: [-10, 4] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(false)
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('12px')
  })

  it('keep a tag that has no room on the other side where it is, and never draw it over its shape', () => {
    const { scroller, tagNode } = frameWith({ side: 'after', tag: [316, 395], shape: [30, 36] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(false)
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('')
  })

  it('start from where the tags naturally stand each time, so that a tag put aside comes back when the frame is moved', () => {
    const { scroller, tagNode } = frameWith({ side: 'after', tag: [316, 395], shape: [399, 411] })
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(true)
    tagNode.getBoundingClientRect = () => boxOf(120, 184)
    keepTagsInView(scroller)
    expect(tagNode.classList.contains(FLIP)).toBe(false)
    expect(tagNode.style.getPropertyValue(SHIFT)).toBe('')
  })
})
