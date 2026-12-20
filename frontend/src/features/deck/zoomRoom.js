// How much height a screen of Deck has to draw itself whole in (what its "fit" button measures against). No request.

const num = (value) => parseFloat(value) || 0

/**
 * The height left in `view` (the element that scrolls) for what stands under `head` in `pane`: the view's height less what stands over the pane (its padding and the bars of the seat), the
 * pane's own `head` and the gap under it, and the padding under the pane.
 */
export function roomUnder(view, pane, head) {
  const over = pane.getBoundingClientRect().top - view.getBoundingClientRect().top + view.scrollTop
  return view.clientHeight - over - (head?.offsetHeight ?? 0) - num(getComputedStyle(pane).rowGap) - num(getComputedStyle(view).paddingBottom)
}
