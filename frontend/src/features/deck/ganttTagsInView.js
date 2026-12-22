// Keeps the small tags of the gantt ("Due 12/28") inside the part of the chart the frame shows. The gantt scrolls sideways as one piece, so where a tag falls in the frame is known only from the boxes drawn:
// a tag that would run over the frame's right edge stands on the left of its shape, and one that would run under its left edge stands on the right; where the shape is itself out of view, the tag that
// still shows in part is drawn that much further in, away from its shape, so that it is read whole. Called by `useGanttTagsInView.js`.

const TAG = '.deck-gantt-tag[data-side]'
const SHAPE = '.deck-gantt-bar, .deck-gantt-edge'
const FLIPPED = 'deck-gantt-tag-flip'
const SHIFT = '--tag-shift'
// What a tag keeps from its shape and from the frame's edge.
const GAP_PX = 6

/**
 * The side a tag ends on: the side it stands on by nature, or the other when it is cut there and fits on the other.
 * @param {boolean} standsAfter the tag stands on the right of its shape by nature
 * @param {DOMRect} frame
 * @param {DOMRect} box the tag's box where it stands by nature
 * @param {DOMRect} shapeBox
 */
function sideOf(standsAfter, frame, box, shapeBox) {
  const isCut = standsAfter ? box.right > frame.right : box.left < frame.left
  const kept = { flipped: false, after: standsAfter, left: box.left, right: box.right }
  if (!isCut) return kept
  // on the other side the tag has the room if it does not run over the frame's edge on that side (over the other edge it is drawn in, below)
  const left = standsAfter ? shapeBox.left - GAP_PX - box.width : shapeBox.right + GAP_PX
  const hasRoom = standsAfter ? left >= frame.left : left + box.width <= frame.right
  return hasRoom ? { flipped: true, after: !standsAfter, left, right: left + box.width } : kept
}

/**
 * Put each tag of `scroller` on the side of its shape where it is in view, as far as that side has the room, and draw a tag that still runs over the edge in part further in, away from its shape.
 * @param {HTMLElement} scroller the frame that scrolls the chart sideways
 */
export function keepTagsInView(scroller) {
  const frame = scroller.getBoundingClientRect()
  for (const tag of scroller.querySelectorAll(TAG)) {
    tag.classList.remove(FLIPPED)
    tag.style.removeProperty(SHIFT)
    const shape = tag.parentElement?.querySelector(SHAPE)
    if (!shape) continue
    const side = sideOf(tag.dataset.side === 'after', frame, tag.getBoundingClientRect(), shape.getBoundingClientRect())
    if (side.flipped) tag.classList.add(FLIPPED)
    // the tag on the left of its shape is drawn further left, the one on the right further right: never over its shape
    const shift = side.after ? frame.left + GAP_PX - side.left : frame.right - GAP_PX - side.right
    const isCutInPart = side.after ? side.left < frame.left + GAP_PX && side.right > frame.left : side.right > frame.right - GAP_PX && side.left < frame.right
    if (isCutInPart && (side.after ? shift > 0 : shift < 0)) tag.style.setProperty(SHIFT, `${Math.round(shift)}px`)
  }
}
