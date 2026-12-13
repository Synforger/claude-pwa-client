// Counts what sticks out of its frame on a screen of Deck, and says where. The one rule of "nothing leaves its frame" lives here: the scenario
// (scenarios/_golden/deck-no-overflow.spec.js) reads the list of this and wants it empty.
//
// A thing is counted once for each rule it breaks:
//   box     an element's box stands past the right or the left side of its parent's box, and the parent neither clips it nor scrolls it
//   text    an element's content is wider than the element, and the element lets it show (`overflow-x: visible`). Only what stands in the flow of the element is
//           measured: a box placed with `position: absolute` or `fixed` inside it (an event of the calendar that runs over several days, a badge) is placed on
//           purpose and the width it reaches out to is not counted, the same as in the box rule; the text it holds is asked of that box itself
//   screen  the page, the screen of Deck or one of the frames it is made of can be moved sideways
// What is meant to be moved sideways (the columns of the kanban, the days of the gantt) is a frame that scrolls (`overflow-x: auto`), so what it
// holds is measured against its own parent as everything is, and the region itself against the screen. A box placed with `position: absolute`
// or `fixed` (a badge on a corner, a window over the screen) is placed on purpose and is left out of the box rule. A row of a table takes its width from
// its cells and a border on it is not part of the width it reports, so the text rule is not asked of the rows and row groups of a table (its cells are).

// What a sub-pixel rounding of a box may add.
const TOLERANCE_PX = 1
// What the screen of Deck is made of, from the page down: none of them may be wider than the room it has.
const FRAMES = ['.deck-screen', '.deck-columns', '.deck-view', '.deck-seat', '.deck-pane']

/**
 * @param {import('@playwright/test').Page} page
 * @returns {Promise<string[]>} one line for each thing that sticks out: the rule, how far in px, and the element
 */
export function findOverflows(page) {
  return page.evaluate(({ tolerance, frames }) => {
    const root = document.querySelector('[data-testid=deck-screen]')
    if (!root) return ['screen: the screen of Deck is not open']
    const found = []
    const describe = (el) => {
      const testid = el.getAttribute('data-testid')
      const label = testid ? `[${testid}]` : `.${[...el.classList].slice(0, 2).join('.')}`
      const text = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 20)
      return `${el.tagName.toLowerCase()}${label} "${text}"`
    }
    const takesRoom = (el) => {
      const rect = el.getBoundingClientRect()
      return rect.width > 0 && rect.height > 0 && getComputedStyle(el).visibility !== 'hidden'
    }
    const isPlaced = (el) => ['absolute', 'fixed'].includes(getComputedStyle(el).position)
    // The right edge of what stands in the flow of `el`: its text and the boxes of its children, down through the children that let their content show.
    // A box placed on purpose is left out, and so is what a child that clips (`overflow-x` other than visible) holds, since that is not seen.
    const flowRight = (el) => {
      let right = -Infinity
      const walk = (node) => {
        for (const child of node.childNodes) {
          if (child.nodeType === Node.TEXT_NODE) {
            if (!child.textContent.trim()) continue
            const range = document.createRange()
            range.selectNodeContents(child)
            for (const rect of range.getClientRects()) right = Math.max(right, rect.right)
          } else if (child.nodeType === Node.ELEMENT_NODE && !isPlaced(child) && getComputedStyle(child).display !== 'none') {
            right = Math.max(right, child.getBoundingClientRect().right)
            if (getComputedStyle(child).overflowX === 'visible') walk(child)
          }
        }
      }
      walk(el)
      return right
    }
    const parentBox = (el) => {
      let parent = el.parentElement
      while (parent && getComputedStyle(parent).display === 'contents') parent = parent.parentElement
      return parent
    }

    for (const el of [root, ...root.querySelectorAll('*')].filter(takesRoom)) {
      const style = getComputedStyle(el)
      const parent = el === root ? null : parentBox(el)
      const placed = style.position === 'absolute' || style.position === 'fixed'
      if (parent && !placed && getComputedStyle(parent).overflowX === 'visible') {
        const rect = el.getBoundingClientRect()
        const frame = parent.getBoundingClientRect()
        const right = rect.right - frame.right
        const left = frame.left - rect.left
        if (right > tolerance) found.push(`box right +${Math.round(right)}px: ${describe(el)} in ${describe(parent)}`)
        else if (left > tolerance) found.push(`box left +${Math.round(left)}px: ${describe(el)} in ${describe(parent)}`)
      }
      // `scrollWidth` also counts a box placed on purpose, so it only says where to look: the width past the frame is measured again, from the flow.
      const wider = el.scrollWidth - el.clientWidth > tolerance ? flowRight(el) - (el.getBoundingClientRect().left + el.clientLeft + el.clientWidth) : 0
      const isTablePart = style.display.startsWith('table-row') || style.display.startsWith('table-header') || style.display.startsWith('table-footer')
      if (style.overflowX === 'visible' && !isTablePart && el.clientWidth > 0 && wider > tolerance) found.push(`text ${wider}px past its frame: ${describe(el)}`)
    }

    const page = document.scrollingElement
    if (page.scrollWidth - window.innerWidth > tolerance) found.push(`screen: the page is ${page.scrollWidth - window.innerWidth}px wider than the window`)
    for (const selector of frames) {
      for (const el of root.querySelectorAll(selector)) {
        if (el.scrollWidth - el.clientWidth > tolerance) found.push(`screen: ${describe(el)} moves sideways by ${el.scrollWidth - el.clientWidth}px`)
      }
    }
    if (root.scrollWidth - root.clientWidth > tolerance) found.push(`screen: the screen moves sideways by ${root.scrollWidth - root.clientWidth}px`)
    return found
  }, { tolerance: TOLERANCE_PX, frames: FRAMES })
}
