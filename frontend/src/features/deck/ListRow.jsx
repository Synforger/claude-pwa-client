// One row of the list: a handle to drag it among its brothers, the fold of its children, the title, and under it the state, due
// day, health, assignee, marks and labels.

import { describeRow } from './boardRow.js'
import { labelOr } from './labelOr.js'

const INDENT_PX = 18

function Meta({ row, advice, t }) {
  const info = describeRow(row.item, advice)
  return (
    <span className="deck-row-meta">
      <span className={`deck-row-state deck-row-state-${info.state}`} data-testid="deck-list-state">{t(`deck.state_${info.state}`)}</span>
      {info.due && <span className={`deck-row-due${info.dueMark ? ` deck-row-due-${info.dueMark}` : ''}`} data-testid="deck-list-due">{t('deck.due', { date: info.due })}</span>}
      {info.deadline && <span className="deck-row-deadline" data-testid="deck-list-deadline">{t('deck.deadline', { date: info.deadline })}</span>}
      {info.health && <span className={`deck-health deck-health-${info.health}`} data-testid="deck-list-health">{t(`deck.health_${info.health}`)}</span>}
      {info.advice && <span className={`deck-health deck-health-advice deck-health-${info.advice}`} data-testid="deck-list-advice">{t('deck.health_advice', { health: labelOr(t, `deck.health_${info.advice}`, info.advice) })}</span>}
      {info.isOperator && <span className="deck-row-tab" data-testid="deck-list-assignee">{t('deck.assignee_operator')}</span>}
      {info.assignee && <span className="deck-row-assignee" data-testid="deck-list-assignee">{info.assignee}</span>}
      {info.marks.map((mark) => (
        <span key={mark} className="deck-mark" title={labelOr(t, `deck.mark_${mark}_hint`, mark)} data-testid="deck-list-mark" data-mark={mark}>{labelOr(t, `deck.mark_${mark}`, mark)}</span>
      ))}
      {info.labels.map((label) => <span key={label} className="deck-row-label">#{label}</span>)}
    </span>
  )
}

export default function ListRow({ row, advice, parent, isWay, isDragging, drop, handleProps, onToggle, t }) {
  const { item, depth, childCount, open } = row
  const classes = ['deck-list-row', `deck-list-row-${item.level}`]
  if (isWay) classes.push('deck-list-row-way')
  if (isDragging) classes.push('deck-list-row-dragging')
  if (drop) classes.push(`deck-list-row-drop-${drop}`)
  return (
    <div
      className={classes.join(' ')}
      style={{ paddingLeft: depth * INDENT_PX }}
      data-testid="deck-list-row"
      data-row-id={item.id}
      data-parent={parent}
      data-level={item.level}
      data-way={isWay ? 'true' : undefined}
    >
      <button type="button" className="deck-list-handle" aria-label={t('deck.drag_handle', { title: item.title })} title={t('deck.drag_hint')} data-testid="deck-list-handle" {...handleProps}>⠿</button>
      {childCount > 0
        ? <button type="button" className="deck-list-fold" onClick={onToggle} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: item.title })} data-testid="deck-list-fold">{open ? '▾' : '▸'}</button>
        : <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />}
      <div className="deck-list-main">
        <span className="deck-list-title" data-testid="deck-list-title">
          {item.title}
          {childCount > 0 && !open && <span className="deck-list-count" data-testid="deck-list-count">{childCount}</span>}
        </span>
        <Meta row={row} advice={advice} t={t} />
      </div>
    </div>
  )
}
