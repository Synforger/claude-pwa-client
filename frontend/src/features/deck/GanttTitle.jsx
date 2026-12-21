// The title cell of a row of the gantt, as the list draws the same row: a line at the left for each level down to its own, the fold of its
// children (a goal, a project; a task's are folded on the line of its subtasks), the name tag, the mark of its state and its title.
// The line of a task's subtasks holds their fold, their number and how many wait for the operator. A project names the milestones it works toward ("→ <milestone>") and a milestone the projects tied to it, in the title column.
// The band of a label under a project (`label`) has the label's name in place of a title (no press: it is not a row) and a folded line (`folded`) of a task under its other labels says where else it stands.
// The title is a button: pressing it goes where the row lives (`pressRow`: the page of a goal, a project or a milestone, the sheet of a task on its project's page).
// With `inline` (a narrow view with no title column) the title stands beside the bar and has no lines of the levels at its left: the fold, the name tag and the colour say the level.

import LevelTag from './LevelTag.jsx'
import MilestoneTag from './MilestoneTag.jsx'
import { pressRow } from './openSheetPress.js'

const STATE_MARKS = { doing: '▶', waiting: '\u23F8\uFE0E', done: '✓', cancelled: '✕', provisional: '仮' }
const FOLDING_KINDS = new Set(['goal', 'project'])
const STATE_KINDS = new Set(['task', 'subtask'])

function Fold({ node, toggle, t, children }) {
  const { item, open } = node
  return (
    <button type="button" className="deck-list-fold deck-gantt-fold" onClick={() => toggle(item)} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: item.title })} data-testid="deck-gantt-fold">
      {open ? '▾' : '▸'}{children}
    </button>
  )
}

export default function GanttTitle({ row, label, toggle, inline = false, today, t }) {
  const { kind, item, node } = row
  const mark = STATE_MARKS[item.state]
  return (
    <span className={`deck-gantt-title deck-gantt-level-${kind}${inline ? ' deck-gantt-title-inline' : ''}`} title={label} data-testid="deck-gantt-title" data-level={kind}>
      {!inline && row.guides.map((level, at) => <i key={at} className={`deck-gantt-guide deck-gantt-guide-${level}`} aria-hidden="true" />)}
      {kind === 'subs' ? (
        <>
          <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />
          <LevelTag level="subtask" />
          <Fold node={node} toggle={toggle} t={t}> <span data-testid="deck-gantt-count">{t('deck.list_subs_count', { count: node.children.length })}</span></Fold>
          {row.asked.count > 0 && <span className="deck-you" data-testid="deck-gantt-your-turn">{t('deck.list_your_turn', { count: row.asked.count })}</span>}
        </>
      ) : kind === 'label' ? (
        <>
          <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />
          <span className={`deck-gantt-label-name${row.labelName === null ? ' dim' : ''}`} data-testid="deck-gantt-label-name" data-label={row.labelName ?? ''}>{row.labelName === null ? t('deck.label_none') : `#${row.labelName}`}</span>
          <span className="dim" data-testid="deck-gantt-label-count">{row.node.children.length}</span>
        </>
      ) : kind === 'folded' ? (
        <>
          <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />
          <button type="button" className="deck-gantt-title-text" aria-label={t('deck.gantt_pick', { title: item.title })} onClick={() => pressRow(item)} data-testid="deck-gantt-pick">{item.title}</button>
          <span className="dim deck-gantt-folded-note" data-testid="deck-gantt-folded-note">{t('deck.label_elsewhere', { count: row.alsoIn })}</span>
        </>
      ) : (
        <>
          {FOLDING_KINDS.has(kind) && node.children.length > 0
            ? <Fold node={node} toggle={toggle} t={t} />
            : <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />}
          {kind === 'milestone' && <span className="deck-gantt-milestone-mark" aria-hidden="true">◆</span>}
          {kind !== 'subtask' && !(kind === 'milestone' && inline) && <LevelTag level={kind} />}
          {STATE_KINDS.has(kind) && mark && <span className="deck-gantt-state" title={t(`deck.state_${item.state}`)} data-testid="deck-gantt-state" data-state={item.state}>{mark}</span>}
          <button type="button" className="deck-gantt-title-text" aria-label={t('deck.gantt_pick', { title: item.title })} onClick={() => pressRow(item)} data-testid="deck-gantt-pick">{item.title}</button>
          {!inline && row.milestones.map((milestone) => <MilestoneTag key={milestone.id} milestone={milestone} t={t} today={today} testId="deck-gantt-milestone-tag" />)}
          {!inline && kind === 'milestone' && row.projects.length > 0 && <span className="deck-gantt-milestone-projects" title={row.projects.map((project) => project.title).join(' / ')} data-testid="deck-gantt-milestone-projects">{row.projects.map((project) => project.title).join(' / ')}</span>}
        </>
      )}
    </span>
  )
}
