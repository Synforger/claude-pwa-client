// The projects tied to a milestone as the milestone page's table: each with its theme, how far it has come, and the tasks that remain up to the milestone's day (each a line that opens its sheet), then the tasks
// whose day is after it, in red with how many days after. A task with no day is not counted, and the table says how many. Used by `Page.jsx`.

import LevelTag from '../LevelTag.jsx'
import { dayText } from '../listFormat.js'
import { daysBetween } from './pageDays.js'
import { progressOf } from './pageProgress.js'
import { openPage, openRowOnPage } from './pageState.js'
import { descendantsOf, projectsOfMilestone } from './pageTree.js'

const isOpen = (row) => row.state !== 'done' && row.state !== 'cancelled'

/** @param {{ milestone: object, book: { items: object[] }, today: string | null, t: Function }} props */
export default function MilestoneProjects({ milestone, book, today, t }) {
  const projects = projectsOfMilestone(book, milestone)
  const goalOf = (project) => book.items.find((row) => row.id === project.parent_id)
  return (
    <section className="deck-page-rows" aria-label={t('deck.page_milestone_projects')} data-testid="deck-page-milestone-projects">
      {projects.length > 0 && (
        <div className="deck-page-milestone-head" data-testid="deck-page-milestone-head">
          <span>{t('deck.page_milestone_col_project')}</span>
          <span>{t('deck.page_milestone_col_theme')}</span>
          <span>{t('deck.page_milestone_col_progress')}</span>
          <span>{t('deck.page_milestone_col_remaining')}</span>
        </div>
      )}
      {projects.map((project) => {
        const tasks = descendantsOf(book.items, project.id).filter((row) => row.level === 'task' && isOpen(row))
        const before = tasks.filter((row) => row.due && milestone.due && row.due <= milestone.due)
        const after = tasks.filter((row) => row.due && milestone.due && row.due > milestone.due)
        const undated = tasks.filter((row) => !row.due).length
        const progress = progressOf(project) ?? { done: 0, total: 0 }
        const goal = goalOf(project)
        return (
          <article key={project.id} className="deck-page-milestone-project" data-testid="deck-page-milestone-project">
            <div className="deck-page-cell deck-page-cell-title">
              <LevelTag level="project" />
              <button type="button" className="deck-sheet-open deck-list-title" onClick={() => openPage({ kind: 'project', book: project.book, id: project.id })}>{project.title}</button>
            </div>
            {goal && <button type="button" className="deck-page-chip deck-page-chip-goal" onClick={() => openPage({ kind: 'goal', book: goal.book, id: goal.id })}>{goal.title}</button>}
            <span>{t('deck.page_progress_short', { done: progress.done, total: progress.total })}</span>
            <div className="deck-page-remaining">
              <p className="dim">{t('deck.page_remaining_before', { day: dayText(milestone.due, today), count: before.length })}</p>
              <ul>{before.map((row) => <li key={row.id}><button type="button" className="deck-page-link" onClick={() => openRowOnPage(row)}>{row.title}</button> {dayText(row.due, today)}</li>)}</ul>
              {after.length > 0 && <p className="dim">{t('deck.page_remaining_after', { day: dayText(milestone.due, today), count: after.length })}</p>}
              <ul>
                {after.map((row) => (
                  <li key={row.id}>
                    <button type="button" className="deck-page-link" onClick={() => openRowOnPage(row)}>{row.title}</button>{' '}
                    <b className="deck-page-late">{dayText(row.due, today)} ({t('deck.page_days_after', { count: daysBetween(milestone.due, row.due) ?? 0 })})</b>
                  </li>
                ))}
              </ul>
              {undated > 0 && <p className="dim">{t('deck.page_remaining_undated', { count: undated })}</p>}
            </div>
          </article>
        )
      })}
      {projects.length === 0 && <p className="deck-page-empty dim" data-testid="deck-page-milestone-empty">{t('deck.page_milestone_empty')}</p>}
    </section>
  )
}
