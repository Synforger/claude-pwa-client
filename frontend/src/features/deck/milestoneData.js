// The milestone: a day by which something is to be done, on an axis of its own beside the tree of goals. A milestone is a row of the level `milestone` (its day is `due`,
// the tier that holds it `owner`) that no row holds; a project works toward it by being under it (its `parent_id`, the first one) or by a line of the kind `milestone` (`links`, from the project to the milestone), a project
// toward any number of them and a milestone with any number of projects. The list and the gantt draw each milestone with the projects tied to it, and a project with the
// milestones it works toward. No screen, no request.

import { isClosed, isHiddenProvisional } from './boardData.js'
import { daysBetween } from './ganttRange.js'
import { dayText } from './listFormat.js'
import { rowMatcher } from './rowScope.js'
import { tierResolver } from './tierId.js'

export const MILESTONE = 'milestone'
export const isMilestone = (item) => item.level === MILESTONE

/** The two lookups of a book's milestone ties (a project's first milestone is its parent, the later ones are lines), over the rows it holds: `projectsOf` (milestone id → the projects tied to it) and `milestonesOf` (project id → the milestones it works toward that are not done or cancelled), each in the milestone's day then its number. */
export function milestoneLines(book) {
  const byId = new Map(book.items.map((item) => [item.id, item]))
  const projectsOf = new Map()
  const milestonesOf = new Map()
  const tie = (project, milestone) => {
    if ((projectsOf.get(milestone.id) || []).includes(project)) return
    projectsOf.set(milestone.id, [...(projectsOf.get(milestone.id) || []), project])
    // A project's tag names the milestones still ahead of it: one that is done or cancelled is no longer something it works toward.
    if (!isClosed(milestone)) milestonesOf.set(project.id, [...(milestonesOf.get(project.id) || []), milestone])
  }
  for (const project of book.items) {
    const parent = project.level === 'project' ? byId.get(project.parent_id) : null
    if (parent && isMilestone(parent)) tie(project, parent)
  }
  for (const link of book.links || []) {
    if (link.kind !== MILESTONE || link.other_id == null) continue
    const project = byId.get(link.item_id)
    const milestone = byId.get(link.other_id)
    if (!project || !milestone || project.level !== 'project' || !isMilestone(milestone)) continue
    tie(project, milestone)
  }
  const byDay = (a, b) => (a.due || '9999-12-31').localeCompare(b.due || '9999-12-31') || a.id - b.id
  for (const list of milestonesOf.values()) list.sort(byDay)
  for (const list of projectsOf.values()) list.sort((a, b) => a.position - b.position || a.id - b.id)
  return { projectsOf, milestonesOf }
}

/**
 * The milestones of a book that the view shows, in the order of their days, each with the projects tied to it that the view shows. A done milestone is left out unless `showDone`, a cancelled one unless `showCancelled`, a
 * provisional one unless `showProvisional`; with a tier the view is narrowed to, a milestone stays when it is that tier's or a project tied to it is.
 * @param {import('./boardData.js').Book} book
 * @param {{ scope: import('./tierId.js').Tier | null, showDone: boolean, showCancelled: boolean, showProvisional?: boolean }} view
 * @returns {{ item: import('./boardData.js').Item, projects: import('./boardData.js').Item[], isWay: boolean }[]}
 */
export function milestoneRows(book, { scope, showDone, showCancelled, showProvisional = false }) {
  const { projectsOf } = milestoneLines(book)
  const matches = rowMatcher(scope, tierResolver(book.items))
  const shown = (item) => (item.state === 'done' ? showDone : item.state === 'cancelled' ? showCancelled : true) && !isHiddenProvisional(item, showProvisional)
  const rows = []
  for (const item of book.items) {
    if (!isMilestone(item) || !shown(item)) continue
    const projects = (projectsOf.get(item.id) || []).filter(shown)
    const own = !matches || matches(item)
    if (!own && !projects.some(matches)) continue
    rows.push({ item, projects: matches ? projects.filter(matches) : projects, isWay: !own })
  }
  return rows.sort((a, b) => (a.item.due || '9999-12-31').localeCompare(b.item.due || '9999-12-31') || a.item.id - b.item.id)
}

/** The tag a project or a gantt row wears for a milestone it works toward: `→ ◆ 12/24` (the title stays in the tag's tooltip), or the title when the milestone has no day. */
export function milestoneTagText(milestone, t, today) {
  return milestone.due ? t('deck.milestone_to_day', { day: dayText(milestone.due, today) }) : t('deck.milestone_to', { title: milestone.title })
}

/** How far off the day of a milestone that is not closed is: `3 days left`, `Today`, `2 days late`; nothing for a closed one, one with no day, or when today is not known. */
export function milestoneLeftText(milestone, t, today) {
  if (!milestone.due || !today || isClosed(milestone)) return ''
  const days = daysBetween(today, milestone.due)
  if (days === 0) return t('deck.milestone_left_today')
  return days > 0 ? t('deck.milestone_left', { days }) : t('deck.milestone_late', { days: -days })
}
