// The drawer of a row of "your turn": a ▸ at the start of the row that opens what the row holds under it: first what it asks and why in sentences
// (`RowSummary.jsx`), then the conclusion, the recommendation and the candidates, the days, who asked and why, and the one button that decides by the recommendation. A row is shut at first; the rest of
// the screen stays quiet and the operator opens the rows to look into. Used by the three kinds of row.

import { originOf } from './originView.js'
import RowForm from './RowForm.jsx'
import RowSummary from './RowSummary.jsx'

/** The ▸ / ▾ that opens and shuts the drawer of the row titled `title`. */
export function DrawerToggle({ open, onToggle, title, t }) {
  return (
    <button
      type="button" className="deck-turn-toggle" aria-expanded={open} aria-label={t(open ? 'deck.turn_drawer_close' : 'deck.turn_drawer_open', { title })}
      onClick={onToggle} data-testid="deck-row-toggle"
    >
      {open ? '▾' : '▸'}
    </button>
  )
}

function Field({ name, testid, children }) {
  return (
    <div className="deck-turn-field" data-testid={testid}>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  )
}

/** The name of a field with the mark that it is the row above's, when it is. */
const aboveMark = (row, name, text, t) => (row.fromAbove.includes(name) ? `${text} ${t('deck.from_above')}` : text)

/** The three lines that say why the row is made: where it came from (a link), its purpose when it is not what the row asks with, and whom it is for. */
function WhyFields({ row, t }) {
  const origin = originOf(row.origin, t)
  const forWhom = row.forWhom || (row.forOperator ? t('deck.assignee_operator') : '')
  const purpose = row.shownPurpose && row.shownPurpose !== row.why ? row.shownPurpose : ''
  return (
    <>
      {origin && (
        <Field name={t('deck.turn_d_origin')} testid="deck-drawer-origin">
          {origin.href
            ? <a href={origin.href} {...(origin.external ? { target: '_blank', rel: 'noopener noreferrer' } : {})} data-testid="deck-drawer-origin-link">{origin.text}</a>
            : origin.text}
          {row.fromAbove.includes('origin') && ` ${t('deck.from_above')}`}
        </Field>
      )}
      {purpose && <Field name={t('deck.turn_d_purpose')} testid="deck-drawer-purpose">{aboveMark(row, 'purpose', purpose, t)}</Field>}
      {forWhom && <Field name={t('deck.turn_d_for_whom')} testid="deck-drawer-for-whom">{aboveMark(row, 'for_whom', forWhom, t)}</Field>}
    </>
  )
}

/**
 * @param {{ row: object, counterpart: object | null, t: Function, children?: import('react').ReactNode }} props `children` are the buttons under the fields
 */
export function RowDrawer({ row, counterpart, t, children }) {
  const days = [row.due && t('deck.list_due', { date: row.due }), row.deadline && `${t('deck.list_deadline', { date: row.deadline })}${row.deadlineWith ? ` (${row.deadlineWith})` : ''}`].filter(Boolean)
  return (
    <div className="deck-turn-drawer" data-testid="deck-row-drawer">
      <RowForm row={row} t={t} />
      <RowSummary row={row} t={t} />
      <dl className="deck-turn-fields">
        {!row.hasForm && row.conclusion && <Field name={t('deck.turn_d_conclusion')} testid="deck-drawer-conclusion">{row.conclusion}</Field>}
        {!row.hasForm && row.recommendation && <Field name={t('deck.turn_d_recommendation')} testid="deck-drawer-recommendation">{row.recommendation}</Field>}
        {!row.hasForm && row.candidates.length > 0 && (
          <Field name={t('deck.turn_d_candidates')} testid="deck-drawer-candidates">
            {row.candidates.map((candidate) => (
              <span key={candidate} className={`deck-turn-candidate${candidate === row.recommendation ? ' deck-turn-candidate-recommended' : ''}`}>{candidate}</span>
            ))}
          </Field>
        )}
        {days.length > 0 && <Field name={t('deck.turn_d_days')} testid="deck-drawer-days">{days.join(' · ')}</Field>}
        {counterpart?.name && <Field name={t('deck.turn_d_asked')} testid="deck-drawer-asked">{counterpart.name}</Field>}
        {row.why && <Field name={t('deck.turn_d_why')} testid="deck-drawer-why">{row.why}</Field>}
        <WhyFields row={row} t={t} />
        {row.answer && <Field name={t('deck.turn_d_answer')} testid="deck-drawer-answer">{row.answer}</Field>}
        {row.evidence && <Field name={t('deck.turn_d_evidence')} testid="deck-drawer-evidence">{row.evidence}</Field>}
      </dl>
      {children}
    </div>
  )
}
