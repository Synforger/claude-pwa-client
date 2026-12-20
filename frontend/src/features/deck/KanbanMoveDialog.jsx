// The window that opens when the backend refuses to move a card: what holds the move back, and the fields that can be typed (the three
// estimates, the three actuals, the proof of done). A dependency that is not done cannot be solved by typing, so while one holds the card the
// window gives the reasons and "Back" only, with no field. What is typed is written to the task and the move is asked again; a new refusal
// changes what the window says.

import { useState } from 'react'
import { ACTUAL_FIELDS, ESTIMATE_FIELDS, EVIDENCE_FIELD, canEnter, entryRequest, readRefusal } from './kanbanMove.js'
import { useDialogEscape } from './useDialogEscape.js'

const AMOUNT_LABEL = { head_pct: 'deck.kanban_field_head', children_pct: 'deck.kanban_field_children', hours: 'deck.kanban_field_hours' }

function AmountGroup({ title, note, names, values, onChange, disabled, t }) {
  return (
    <fieldset className="deck-kanban-group" disabled={disabled} data-testid="deck-kanban-group">
      <legend>{title}{note && <span className="deck-kanban-group-note"> {note}</span>}</legend>
      <div className="deck-kanban-fields">
        {names.map((name) => (
          <label key={name} className="deck-kanban-field">
            <span>{t(AMOUNT_LABEL[name.replace(/^(estimate|actual)_/, '')])}</span>
            <input type="text" inputMode="decimal" value={values[name] ?? ''} placeholder={t('deck.kanban_field_empty')} onChange={(event) => onChange(name, event.target.value)} data-testid={`deck-kanban-input-${name}`} />
          </label>
        ))}
      </div>
    </fieldset>
  )
}

/**
 * @param {{ card: import('./kanbanData.js').KanbanCard, to: string, codes: string[], titleOf: (id: number) => string, busy: boolean,
 *   onSubmit: (request: { changes: Record<string, number>, evidence?: string }) => void, onClose: () => void, t: Function }} props
 */
export default function KanbanMoveDialog({ card, to, codes, titleOf, busy, onSubmit, onClose, t }) {
  useDialogEscape(onClose)
  const [values, setValues] = useState({})
  const refusal = readRefusal(codes)
  const change = (name, text) => setValues((was) => ({ ...was, [name]: text }))
  // Taking a task up asks for the estimates only; what moving it to done will ask for is shown faint under them.
  const later = to === 'doing' && refusal.estimates && !refusal.actuals && !refusal.evidence
  const canType = refusal.dependencies.length === 0 && (refusal.estimates || refusal.actuals || refusal.evidence)
  const ready = canEnter(refusal, values) && !busy
  const submit = () => {
    const request = entryRequest(refusal, values)
    if (request && ready) onSubmit(request)
  }
  const target = t(`deck.state_${to}`)

  return (
    <div className="deck-kanban-overlay" data-testid="deck-kanban-overlay">
      <div className="deck-kanban-dialog" role="dialog" aria-modal="true" aria-labelledby="deck-kanban-dialog-title" data-testid="deck-kanban-refused">
        <div className="deck-kanban-dialog-head">
          <strong id="deck-kanban-dialog-title">{t('deck.kanban_move_title', { title: card.item.title })}</strong>
          <span className="dim" data-testid="deck-kanban-move-path">{t(`deck.state_${card.column}`)} → {target}</span>
        </div>
        <ul className="deck-kanban-reasons" data-testid="deck-kanban-reasons">
          {refusal.dependencies.map((id) => <li key={id} data-testid="deck-kanban-reason-dependency"><strong>{t('deck.kanban_refused_dependency', { title: titleOf(id), state: target })}</strong></li>)}
          {refusal.estimates && <li data-testid="deck-kanban-reason-estimate">{t('deck.kanban_refused_estimate')}</li>}
          {refusal.actuals && <li data-testid="deck-kanban-reason-actual">{t('deck.kanban_refused_actual')}</li>}
          {refusal.evidence && <li data-testid="deck-kanban-reason-evidence">{t('deck.kanban_refused_evidence')}</li>}
          {refusal.others.map((code) => <li key={code} data-testid="deck-kanban-reason-other">{t('deck.kanban_refused_other', { code })}</li>)}
        </ul>
        {canType && refusal.estimates && <AmountGroup title={t('deck.kanban_estimates')} names={ESTIMATE_FIELDS} values={values} onChange={change} t={t} />}
        {canType && (refusal.actuals || later) && <AmountGroup title={t('deck.kanban_actuals')} note={later ? t('deck.kanban_later') : null} names={ACTUAL_FIELDS} values={values} onChange={change} disabled={later} t={t} />}
        {canType && (refusal.evidence || later) && (
          <fieldset className="deck-kanban-group" disabled={later} data-testid="deck-kanban-group">
            <legend>{t('deck.kanban_evidence')}{later && <span className="deck-kanban-group-note"> {t('deck.kanban_later')}</span>}</legend>
            <input type="text" className="deck-kanban-evidence" value={values[EVIDENCE_FIELD] ?? ''} placeholder={t('deck.kanban_evidence_hint')} onChange={(event) => change(EVIDENCE_FIELD, event.target.value)} data-testid="deck-kanban-input-evidence" />
          </fieldset>
        )}
        <div className="deck-kanban-dialog-foot">
          <button type="button" className="deck-choice" onClick={onClose} data-testid="deck-kanban-back">{t('deck.kanban_back')}</button>
          {canType && <button type="button" className="deck-choice deck-kanban-submit" disabled={!ready} onClick={submit} data-testid="deck-kanban-submit">{t(to === 'done' ? 'deck.kanban_enter_done' : 'deck.kanban_enter_move')}</button>}
        </div>
      </div>
    </div>
  )
}
