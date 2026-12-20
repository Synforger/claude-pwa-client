// How sure the due day of a row is, as the screens say it: a due day that follows something (a deadline, an event, the due day of another row, or the operator's words) is
// sure and says what it follows, one that follows nothing is an estimate and is drawn pale or dashed. The backend sends `due_kind` (`sure`, `estimate`) and `due_follow`
// (`{ kind, target, title }`); a row from a machine that sends neither is drawn as it always was. No screen, no request. Used by the list, the gantt, the week and the month, and the sheet.

const ESTIMATE = 'estimate'
const SURE = 'sure'

/** Whether the row has a due day that is only an estimate. */
export const isEstimateDue = (item) => !!item.due && item.due_kind === ESTIMATE

/** What the due day follows, as words (`Follows the deadline of Launch`), empty for a day that follows nothing or a row that does not say. */
export function dueFollowText(item, t) {
  const follow = item.due_follow
  if (!follow) return ''
  const title = follow.title ?? (follow.target ? `#${follow.target}` : '')
  return t(`deck.due_follows_${follow.kind}`, { title })
}

/** The words of the due day's kind for a tooltip: what a sure day follows, `Estimated due day` for an estimate, empty for a row with no due day or one that does not say. */
export function dueKindText(item, t) {
  if (!item.due) return ''
  if (item.due_kind === ESTIMATE) return t('deck.due_kind_estimate')
  return item.due_kind === SURE ? dueFollowText(item, t) || t('deck.due_kind_sure') : ''
}
