// The parts a heading of the table is made of, whether it stands as a row of the table (`HeadingRow.jsx`) or in the title column of the gantt (`TableHeading.jsx`): the ▸/▾ that folds it, and the tag and the words of the
// value it stands for (a theme, a milestone or a PJ with its tag, a holder, a state, a band of the due day or a label in words; only a label has a heading for no value, "No label").

import LevelTag from '../LevelTag.jsx'
import { holderOf, holderText } from '../holderLabel.js'
import { openRowTarget } from './openRowTarget.js'
import { useTableBook } from './TableContext.js'

const BAND_WORD = { late: 'overdue', today: 'today', week: 'week', later: 'later', none: 'none' }
/** The level a heading of a kind of row stands for (its tag and its colour). */
export const LEVEL_OF_GROUP = { theme: 'goal', milestone: 'milestone', project: 'project' }

/** The ▸/▾ that folds the rows under a heading. */
export function HeadingFold({ node, open }) {
  const { t, toggle } = useTableBook()
  return <button type="button" className="deck-table-fold" aria-expanded={open} aria-label={t(open ? 'deck.table_fold_shut' : 'deck.table_fold_open')} onClick={() => toggle(node.id)} data-testid="deck-table-fold">{open ? '▾' : '▸'}</button>
}

/** The level tag of a heading that stands for a theme, a milestone or a PJ (nothing for the others). */
export function HeadingTag({ node }) {
  const { group } = node
  return LEVEL_OF_GROUP[group] ? <LevelTag level={LEVEL_OF_GROUP[group]} /> : null
}

/** The words that say which value a heading stands for (a row's title is pressed to open it). */
export function HeadingLabel({ node }) {
  const { t, withAgent } = useTableBook()
  const { group, value, sample } = node
  if (LEVEL_OF_GROUP[group]) {
    return <button type="button" className="deck-table-title-button" onClick={() => openRowTarget(value)} data-testid="deck-table-group-open">{value.title}</button>
  }
  if (group === 'state') return <span>{t(value === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${value}`)}</span>
  if (group === 'due') return <span>{t(`deck.sort_band_${BAND_WORD[value]}`)}</span>
  if (group === 'label') return <span>{value === null ? t('deck.table_no_label') : `#${value}`}</span>
  return <span>{holderText(holderOf(sample.item, sample.tier), { t, withAgent, machine: sample.item.machine || null })}</span>
}

/** The tag and the words of a heading in one line (the gantt's title column). */
export function HeadingTitle({ node }) {
  return (
    <>
      <HeadingTag node={node} />
      <HeadingLabel node={node} />
    </>
  )
}
