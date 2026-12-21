// The heading line over a group of rows when the table is put under headings: a theme (with how many rows under it are open and late), a milestone (in the colour of milestones, with its day and the days left), a PJ (with
// its progress, state and standing), a holder, a state, a band of the due day or a label, with how many rows it holds and the ▸/▾ that folds it. A heading for no value says so ("no milestone"). A heading inside another is
// one step further in.

import LevelTag from '../LevelTag.jsx'
import { isClosed } from '../boardData.js'
import { holderOf, holderText } from '../holderLabel.js'
import { dayText } from '../listFormat.js'
import { milestoneLeftText } from '../milestoneData.js'
import { STATE_MARK } from '../stateMarks.js'
import { LateTasks } from './NameNotes.jsx'
import { CloseButton } from './TableCells.jsx'
import { shownStateOf } from './progressOf.js'
import { openRowTarget } from './openRowTarget.js'
import { useTableBook } from './TableContext.js'

const BAND_WORD = { late: 'overdue', today: 'today', week: 'week', later: 'later', none: 'none' }
const LEVEL_OF_GROUP = { theme: 'goal', milestone: 'milestone', project: 'project' }

/** What Deck worked out under the PJ that heads a group: how far it has come, the state it derived, and how it is going when that is at risk or late. */
function ProjectFacts({ item }) {
  const { t } = useTableBook()
  const { progress, situation } = item
  const state = shownStateOf(item)
  const going = situation && situation.level !== 'on_track' && !isClosed(item) ? situation : null
  return (
    <span className="deck-table-group-facts" data-testid="deck-table-group-facts">
      {progress && progress.total > 0 && <span data-testid="deck-table-group-progress">{t('deck.table_progress_project', { done: progress.done, total: progress.total })}</span>}
      {progress && <span className={`deck-table-state deck-table-state-${state}`} data-testid="deck-table-group-state" data-state={state}>{STATE_MARK[state]} {t(state === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${state}`)}</span>}
      {going && <span className={`deck-situation deck-situation-${going.level}`} title={going.why.join('\n')} data-testid="deck-table-group-situation" data-level={going.level}>{t(`deck.situation_${going.level}`)}</span>}
    </span>
  )
}

function MilestoneFacts({ item }) {
  const { t, today } = useTableBook()
  const left = milestoneLeftText(item, t, today)
  return (
    <span className="deck-table-group-facts" data-testid="deck-table-group-facts">
      {item.due && <span data-testid="deck-table-group-due">{dayText(item.due, today)}</span>}
      {left && <span data-testid="deck-table-group-left">{left}</span>}
    </span>
  )
}

function ThemeFacts({ item }) {
  const { t } = useTableBook()
  const counts = item.theme_counts
  if (!counts) return null
  return <span className="deck-table-group-facts" data-testid="deck-table-group-facts"><span data-testid="deck-table-theme-counts">{t('deck.table_theme_counts', { open: counts.open, late: counts.late })}</span></span>
}

/** The words and tags that say which value a heading stands for. */
function Title({ node }) {
  const { t, withAgent } = useTableBook()
  const { group, value, sample } = node
  if (LEVEL_OF_GROUP[group]) {
    if (!value) return <span>{t(`deck.table_no_${group}`)}</span>
    return (
      <>
        {group === 'milestone' && <span className="deck-table-diamond" aria-hidden="true">◆</span>}
        <LevelTag level={LEVEL_OF_GROUP[group]} />
        <button type="button" className="deck-table-title-button" onClick={() => openRowTarget(value)} data-testid="deck-table-group-open">{value.title}</button>
      </>
    )
  }
  if (group === 'state') return <span>{value ? t(value === 'done_ready' ? 'deck.state_done_ready' : `deck.state_${value}`) : t('deck.table_no_state')}</span>
  if (group === 'due') return <span>{t(`deck.sort_band_${BAND_WORD[value]}`)}</span>
  if (group === 'label') return <span>{value === null ? t('deck.table_no_label') : `#${value}`}</span>
  const holder = holderOf(sample.item, sample.tier)
  return <span>{holder ? holderText(holder, { t, withAgent, machine: sample.item.machine || null }) : t('deck.table_no_assignee')}</span>
}

/** @param {{ node: import('./groupTree.js').Heading, depth: number, open: boolean }} props */
export default function TableHeading({ node, depth, open }) {
  const { t, toggle } = useTableBook()
  const { group, value } = node
  const item = LEVEL_OF_GROUP[group] ? value : null
  return (
    <div className={`deck-table-group deck-table-group-${group}`} style={{ '--deck-table-depth': depth }} data-testid="deck-table-group" data-group={node.id} data-group-kind={group} data-depth={depth}>
      <button type="button" className="deck-table-fold" aria-expanded={open} aria-label={t(open ? 'deck.table_fold_shut' : 'deck.table_fold_open')} onClick={() => toggle(node.id)} data-testid="deck-table-fold">{open ? '▾' : '▸'}</button>
      <span className="deck-table-group-title" data-testid="deck-table-group-title"><Title node={node} /></span>
      <span className="deck-table-group-count">{node.count}</span>
      {item && group === 'project' && <ProjectFacts item={item} />}
      {item && group === 'milestone' && <MilestoneFacts item={item} />}
      {item && group === 'theme' && <ThemeFacts item={item} />}
      {item && <CloseButton item={item} />}
      {item && (group === 'theme' || group === 'project') && <LateTasks item={item} className="deck-table-group-late" />}
    </div>
  )
}
