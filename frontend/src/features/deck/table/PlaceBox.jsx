// The way up to a row as boxes in boxes: the highest row's box holds the box of the row under it, and so on to the nearest one, each in the colour of its own kind (a theme in a theme is yellow in yellow, a milestone in a
// milestone pink in pink). One part draws it wherever a row says where it stands: a cell of the table, the title of a row, the way at the top of a page. A way of more than three boxes shows its first and last and a "…" box
// between; the "…" opens the whole way when it is pressed.

import { useState } from 'react'
import { openRowTarget } from './openRowTarget.js'
import { kindOf } from './rowRelations.js'

/** The boxes a way shows at most before its middle folds into "…". */
const SHOWN_AT_MOST = 3

const TONE_OF_KIND = { theme: 'goal', milestone: 'milestone', project: 'project', task: 'task', request: 'subtask' }
const toneOf = (item) => TONE_OF_KIND[kindOf(item)] ?? 'goal'

/** One box with the boxes under it inside it; the last box is the leaf, drawn as a small pill. */
function Box({ steps, here }) {
  const [step, ...rest] = steps
  const isLeaf = rest.length === 0
  return (
    <span className={`deck-box deck-box-${step.tone}${isLeaf ? ' deck-box-leaf' : ''}${isLeaf && here ? ' deck-box-here' : ''}${step.more ? ' deck-box-more' : ''}`} data-testid={step.more ? 'deck-box-more-box' : 'deck-box'}>
      {step.label}
      {!isLeaf && <Box steps={rest} here={here} />}
    </span>
  )
}

/**
 * @param {{ way: object[], leaf?: import('react').ReactNode, leafTone?: string, here?: boolean, t: Function }} props
 *   `way` the rows above, the highest first (each is pressed to open it); `leaf` the innermost box's own content when the row the way leads to is drawn by the caller (the title of a row, the name of the page), in
 *   the colour `leafTone` (goal, milestone, project, task); without it the last row of `way` is the innermost box. `here` draws the innermost box bold: it is the row the box stands for
 */
export default function PlaceBox({ way, leaf = null, leafTone = 'goal', here = false, t }) {
  const [isOpen, setIsOpen] = useState(false)
  const steps = way.map((item) => ({ key: item.id, tone: toneOf(item), label: <button type="button" className="deck-box-label" onClick={() => openRowTarget(item)} data-testid="deck-table-chip" data-row-id={item.id}>{item.title}</button> }))
  if (leaf) steps.push({ key: 'leaf', tone: leafTone, label: <span className="deck-box-label">{leaf}</span> })
  if (steps.length === 0) return null
  const folded = !isOpen && steps.length > SHOWN_AT_MOST
  const shown = folded
    ? [steps[0], { key: 'more', tone: steps[0].tone, more: true, label: <button type="button" className="deck-box-label" title={t('deck.table_way_open')} onClick={() => setIsOpen(true)} data-testid="deck-table-way-more">…</button> }, steps[steps.length - 1]]
    : steps
  return <Box steps={shown} here={here} />
}
