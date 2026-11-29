// Which rank each box of a flow chart stands on, and the order of the boxes within a rank. Called by layoutFlow.js.

// The arrows that point back to a box on the way to them (a loop, a step to itself), as a set. They take no part in the
// ranks, and are drawn upwards.
export function backArrows(boxCount, arrows) {
  const back = new Set()
  const state = new Array(boxCount).fill('new') // 'new' | 'open' | 'done'
  const outgoing = Array.from({ length: boxCount }, () => [])
  for (const arrow of arrows) outgoing[arrow.from].push(arrow)
  const walk = (box) => {
    state[box] = 'open'
    for (const arrow of outgoing[box]) {
      if (state[arrow.to] === 'open') back.add(arrow)
      else if (state[arrow.to] === 'new') walk(arrow.to)
    }
    state[box] = 'done'
  }
  for (let box = 0; box < boxCount; box++) if (state[box] === 'new') walk(box)
  return back
}

// The rank of each box: the longest way to it along `arrows`, which hold no loop.
export function ranksOf(boxCount, arrows) {
  const ranks = new Array(boxCount).fill(0)
  // without a loop, the longest way has fewer steps than there are boxes
  for (let pass = 1; pass < boxCount; pass++) {
    let moved = false
    for (const { from, to } of arrows) {
      if (ranks[to] >= ranks[from] + 1) continue
      ranks[to] = ranks[from] + 1
      moved = true
    }
    if (!moved) break
  }
  return ranks
}

// Sorts one rank by the mean place of each item's neighbours on the rank `beside`; an item without one keeps its place.
// A place is counted from the middle of a rank, so that ranks of different sizes compare.
function sortByNeighbours(rank, beside, neighboursOf) {
  const placeIn = (row, index) => index - (row.length - 1) / 2
  const weights = new Map(rank.map((item, index) => {
    const places = neighboursOf(item).map((other) => beside.indexOf(other)).filter((at) => at >= 0)
      .map((at) => placeIn(beside, at))
    const own = placeIn(rank, index)
    return [item, places.length === 0 ? own : places.reduce((sum, place) => sum + place, 0) / places.length]
  }))
  rank.sort((a, b) => weights.get(a) - weights.get(b))
}

// Reorders the ranks so that arrows cross less: down by the rank above, up by the rank below, and down once more.
// `links` are the arrows between neighbouring ranks, as { upper, lower } items. The ranks are changed in place.
export function orderRanks(ranks, links) {
  const above = (item) => links.filter((link) => link.lower === item).map((link) => link.upper)
  const below = (item) => links.filter((link) => link.upper === item).map((link) => link.lower)
  const down = () => { for (let r = 1; r < ranks.length; r++) sortByNeighbours(ranks[r], ranks[r - 1], above) }
  const up = () => { for (let r = ranks.length - 2; r >= 0; r--) sortByNeighbours(ranks[r], ranks[r + 1], below) }
  down()
  up()
  down()
}
