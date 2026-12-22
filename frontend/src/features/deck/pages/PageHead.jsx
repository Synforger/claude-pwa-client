// The head of a page, which says why and what: for a goal its title, overview (what there is and what it is held up for; a dashed "not written" while it has none), the shape it aims at, the day it is due and
// the milestones its projects go to; for a project its purpose, what it delivers, when it is done, who holds it and the milestones it goes to; for a milestone its day (and how many days to it), who holds it and when it
// is done, and how many of its PJs and tasks are done. A project and a milestone say the state Deck derives from below (a theme has none: it says how many rows under it are open and late), and a "✎" turns the head into a form (`PageHeadEdit.jsx`). Used by `Page.jsx`.

import { useState } from 'react'
import { dueKindText } from '../dueKind.js'
import LevelTag from '../LevelTag.jsx'
import { dayText } from '../listFormat.js'
import RefLine from '../RefLine.jsx'
import ThemeCounts from '../ThemeCounts.jsx'
import { parseTierId, tierLabel } from '../tierId.js'
import { daysBetween } from './pageDays.js'
import PageHeadEdit from './PageHeadEdit.jsx'
import { derivedStateOf, projectCountsOf, taskCountsOf } from './pageProgress.js'
import { milestonesOfGoal, milestonesOfProject, projectsOfMilestone } from './pageTree.js'
import { openPage } from './pageState.js'

/** The fields each kind of page reads in its head and writes in its form, in order. */
export const HEAD_KEYS = Object.freeze({
  goal: ['title', 'overview', 'done_condition', 'due', 'due_kind'],
  project: ['title', 'purpose', 'deliverable', 'done_condition', 'owner'],
  milestone: ['title', 'due', 'due_kind', 'done_condition', 'owner'],
})

function Fact({ name, full = false, children }) {
  return (
    <div className={`deck-page-fact${full ? ' deck-page-fact-full' : ''}`} data-testid="deck-page-fact" data-fact={name}>
      <dt>{children[0]}</dt>
      <dd>{children[1]}</dd>
    </div>
  )
}

function MilestoneChips({ milestones }) {
  return milestones.map((milestone) => (
    <button key={milestone.id} type="button" className="deck-page-chip deck-page-chip-milestone" onClick={() => openPage({ kind: 'milestone', book: milestone.book, id: milestone.id })} data-testid="deck-page-milestone-chip">
      {milestone.title}{milestone.due ? ` ${milestone.due.slice(5)}` : ''}
    </button>
  ))
}

function StateChip({ item, t }) {
  const derived = derivedStateOf(item)
  const word = derived ? t(`deck.page_derived_${derived}`) : t(`deck.state_${item.state}`)
  return <span className="deck-page-state" data-testid="deck-page-state" data-state={derived ?? item.state}>{word}</span>
}

function SituationChip({ item, t }) {
  const situation = item.situation
  if (!situation) return null
  return <span className={`deck-page-situation deck-page-situation-${situation.level}`} data-testid="deck-page-situation" data-level={situation.level}>{t(`deck.page_situation_${situation.level}`)}</span>
}

/** How far a milestone has come: the PJs tied to it that are done, and the tasks tied to it that are done when the backend counts them. */
function MilestoneCounts({ item, book, t }) {
  const projects = projectCountsOf(projectsOfMilestone(book, item))
  const tasks = taskCountsOf(item)
  return (
    <p className="deck-page-milestone-counts" data-testid="deck-page-milestone-counts">
      <span data-testid="deck-page-milestone-projects">{t('deck.page_progress_project', projects)}</span>
      {tasks && <span data-testid="deck-page-milestone-tasks">{t('deck.page_progress_task', tasks)}</span>}
    </p>
  )
}

/** @param {{ item: object, book: { name: string, items: object[] }, today: string | null, withAgent: boolean, t: Function }} props `item` is the row of the page */
export default function PageHead({ item, book, today, withAgent, t }) {
  const [isEditing, setIsEditing] = useState(false)
  const keys = HEAD_KEYS[item.level]
  const tier = parseTierId(item.owner)
  const owner = item.owner ? (tier ? tierLabel(tier, { withAgent }) : item.owner) : ''
  const ahead = item.level === 'goal' ? milestonesOfGoal(book, item) : item.level === 'project' ? milestonesOfProject(book, item) : []
  const days = item.level === 'milestone' && item.due && today ? daysBetween(today, item.due) : null
  const dueText = item.due ? `${dayText(item.due, today)}${days !== null ? ` · ${days >= 0 ? t('deck.page_days_left', { count: days }) : t('deck.page_days_over', { count: -days })}` : ''}` : ''
  return (
    <header className={`deck-page-head deck-page-head-${item.level}`} data-testid="deck-page-head" data-level={item.level}>
      <div className="deck-page-head-top">
        <LevelTag level={item.level} />
        <h1 data-testid="deck-page-title">{item.title}</h1>
        {item.level === 'goal' ? <ThemeCounts item={item} t={t} testId="deck-page-theme-counts" /> : <><StateChip item={item} t={t} /><SituationChip item={item} t={t} /></>}
        {!isEditing && <button type="button" className="deck-choice" onClick={() => setIsEditing(true)} data-testid="deck-page-edit-open">✎ {t('deck.sheet_edit')}</button>}
      </div>
      {item.level === 'milestone' && <MilestoneCounts item={item} book={book} t={t} />}
      {item.level !== 'goal' && item.situation && item.situation.why.length > 0 && <ul className="deck-page-why" data-testid="deck-page-why">{item.situation.why.map((why) => <li key={why}>{why}</li>)}</ul>}
      {isEditing
        ? <PageHeadEdit item={item} rows={book.items} keys={keys} t={t} onDone={() => setIsEditing(false)} />
        : (
          <dl className="deck-page-facts">
            {item.level === 'goal' && (
              <Fact name="overview" full>
                {t('deck.page_f_overview')}
                {item.overview
                  ? <RefLine text={item.overview} />
                  : <button type="button" className="deck-page-blank" onClick={() => setIsEditing(true)} data-testid="deck-page-blank-overview"><b>{t('deck.page_overview_blank')}</b> {t('deck.page_overview_blank_why')}</button>}
              </Fact>
            )}
            {item.level === 'goal' && item.done_condition && <Fact name="done_condition" full>{t('deck.page_f_goal_shape')}<RefLine text={item.done_condition} /></Fact>}
            {item.level === 'project' && <Fact name="purpose" full>{t('deck.sheet_f_purpose')}{item.purpose ? <RefLine text={item.purpose} /> : <span className="dim">{t('deck.proposal_none')}</span>}</Fact>}
            {item.level === 'project' && <Fact name="deliverable" full>{t('deck.sheet_f_deliverable')}{item.deliverable ? <RefLine text={item.deliverable} /> : <span className="dim">{t('deck.proposal_none')}</span>}</Fact>}
            {item.level !== 'goal' && <Fact name="done_condition" full>{t('deck.sheet_f_done_condition')}{item.done_condition ? <RefLine text={item.done_condition} /> : <span className="dim">{t('deck.proposal_none')}</span>}</Fact>}
            {item.due && (
              <Fact name="due">
                {t(item.level === 'goal' ? 'deck.page_f_goal_due' : 'deck.sheet_f_due')}
                <span>{dueText} {item.level !== 'milestone' && dueKindText(item, t) && <small className="dim">{dueKindText(item, t)}</small>}</span>
              </Fact>
            )}
            {owner && <Fact name="owner">{t('deck.page_f_owner')}<span className="deck-page-chip">{owner}</span></Fact>}
            {ahead.length > 0 && <Fact name="milestones" full>{t(item.level === 'goal' ? 'deck.page_f_goal_milestones' : 'deck.page_f_milestones')}<MilestoneChips milestones={ahead} /></Fact>}
          </dl>
        )}
    </header>
  )
}
