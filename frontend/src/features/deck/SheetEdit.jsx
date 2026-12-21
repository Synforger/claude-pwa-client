// The form of the sheet of a row: the fields a reader changes most stand first, two to a line where they go together (who holds it and its state, its due day and how sure it is, whom it waits for and the day to
// look again, the head's and the children's estimate); the other fields the operator may write (`sheetEdit.js`), with the deadline and whom it was promised to, are folded under "Other fields". What a tab or the
// clock writes (the proof of done, the actual, where it came from) is not offered. "Save" sends what differs from the row (`useItemSave.js`); a refusal stays on the form with its reasons.
// `Control` is also what the head of a page writes its fields with. Used by `ItemSheet.jsx` and `pages/PageHeadEdit.jsx`.

import { useState } from 'react'
import { labelOr } from './labelOr.js'
import { useItemSave } from './useItemSave.js'
import { CHOICE, DAY, LINE, LIST, MOVE_STATES, NUMBER, TEXT, editFieldsOf, hasEstimateBelow, typedFrom } from './sheetEdit.js'

const INPUT_TYPES = { [DAY]: 'date', [NUMBER]: 'number' }

export function Field({ name, children }) {
  return <label className="deck-sheet-edit-field" data-testid="deck-sheet-edit-field" data-field={name}>{children}</label>
}

/** One control of a field of the form: a line, a text, a day, a number, a list, or a choice of values. */
export function Control({ field, typed, set, t }) {
  const { key, kind } = field
  const label = <span>{t(`deck.sheet_f_${key}`)}</span>
  const bind = { value: typed[key], onChange: (event) => set(key, event.target.value), 'data-testid': `deck-sheet-edit-${key}` }
  if (kind === TEXT || kind === LIST) return <Field name={key}>{label}<textarea rows={kind === LIST ? 3 : 2} {...bind} />{kind === LIST && <small>{t('deck.sheet_edit_list_hint')}</small>}</Field>
  if (kind === CHOICE) {
    return (
      <Field name={key}>{label}
        <select {...bind}><option value="">{t('deck.proposal_none')}</option>{field.choices.map((value) => <option key={value} value={value}>{t(`deck.${key}_${value}`)}</option>)}</select>
      </Field>
    )
  }
  return <Field name={key}>{label}<input type={INPUT_TYPES[kind] ?? 'text'} step={kind === NUMBER ? 'any' : undefined} {...bind} /></Field>
}

/** The fields the form puts first, one line each or two that go together; `state` is the move of the state. */
const FIRST_LINES = [['title'], ['done_condition'], ['next_step'], ['assignee', 'state'], ['due', 'due_kind'], ['waiting_on', 'next_check'], ['estimate_head_pct', 'estimate_children_pct'], ['wait_condition']]
/** What a tab or the clock writes: left out of the form, and said so. */
const NOT_WRITTEN = ['done_evidence', 'actual_head_pct', 'actual_children_pct', 'actual_hours']

/** @param {{ item: object, rows: object[], t: Function, onDone: () => void }} props `rows` are the rows of the book of `item`; `onDone` leaves the form (after a save, or on "Back") */
export default function SheetEdit({ item, rows, t, onDone }) {
  const [typed, setTyped] = useState(() => typedFrom(item))
  const { codes, isWriting, save } = useItemSave({ item, rows, onDone })
  const set = (key, value) => setTyped((was) => ({ ...was, [key]: value }))
  const fields = new Map(editFieldsOf(item, rows).filter(({ key }) => !NOT_WRITTEN.includes(key)).map((field) => [field.key, field]))
  const isSummed = hasEstimateBelow(item, rows)
  const first = new Set(FIRST_LINES.flat())
  const others = [...fields.values()].filter(({ key }) => !first.has(key))
  const needsReason = typed.state === 'cancelled' && typed.state !== item.state
  const needsEvidence = typed.state === 'done' && typed.state !== item.state

  const control = (key) => {
    if (key === 'state') {
      return (
        <Field key="state" name="state">
          <span>{t('deck.sheet_f_state')}</span>
          <select value={typed.state} onChange={(event) => set('state', event.target.value)} data-testid="deck-sheet-edit-state">
            {!MOVE_STATES.includes(item.state) && <option value={item.state}>{t(`deck.state_${item.state}`)}</option>}
            {MOVE_STATES.map((value) => <option key={value} value={value}>{t(`deck.state_${value}`)}</option>)}
          </select>
        </Field>
      )
    }
    return fields.has(key) ? <Control key={key} field={fields.get(key)} typed={typed} set={set} t={t} /> : null
  }

  return (
    <form className="deck-sheet-edit" onSubmit={(event) => { event.preventDefault(); save(typed) }} data-testid="deck-sheet-edit">
      {FIRST_LINES.map((line) => {
        const controls = line.map(control).filter(Boolean)
        if (controls.length === 0) return null
        return controls.length === 1 ? controls[0] : <div key={line.join('+')} className="deck-sheet-edit-pair" data-testid="deck-sheet-edit-pair">{controls}</div>
      })}
      {needsReason && <Field name="reason"><span>{t('deck.sheet_edit_reason')}</span><input type="text" value={typed.reason} onChange={(event) => set('reason', event.target.value)} data-testid="deck-sheet-edit-reason" /></Field>}
      {needsEvidence && <Field name="evidence"><span>{t('deck.sheet_edit_evidence')}</span><textarea rows={2} value={typed.evidence} onChange={(event) => set('evidence', event.target.value)} data-testid="deck-sheet-edit-evidence" /></Field>}
      <details className="deck-sheet-edit-others" data-testid="deck-sheet-edit-others">
        <summary>{t('deck.sheet_edit_others')}</summary>
        <Field name="deadline"><span>{t('deck.sheet_f_deadline')}</span><input type="date" value={typed.deadline} onChange={(event) => set('deadline', event.target.value)} data-testid="deck-sheet-edit-deadline" /></Field>
        <Field name="deadline_with"><span>{t('deck.deadline_who')}</span><input type="text" value={typed.deadline_with} placeholder={t('deck.deadline_who_hint')} onChange={(event) => set('deadline_with', event.target.value)} data-testid="deck-sheet-edit-deadline-with" /></Field>
        {others.map((field) => <Control key={field.key} field={field} typed={typed} set={set} t={t} />)}
      </details>
      {isSummed && <p className="dim" data-testid="deck-sheet-edit-summed">{t('deck.sheet_edit_estimate_summed')}</p>}
      <p className="dim deck-sheet-edit-note" data-testid="deck-sheet-edit-note">{t('deck.sheet_edit_not_written')}</p>
      {codes.length > 0 && (
        <ul className="deck-row-refused" role="alert" data-testid="deck-sheet-refused">
          {codes.map((code) => <li key={code}>{labelOr(t, `deck.refusal_${code}`, t('deck.refusal_other', { code }))}</li>)}
        </ul>
      )}
      <div className="deck-sheet-edit-foot">
        <button type="button" className="deck-choice" onClick={onDone} data-testid="deck-sheet-edit-back">{t('deck.write_back')}</button>
        <button type="submit" className="deck-choice deck-row-submit" disabled={isWriting} data-testid="deck-sheet-edit-save">{t('deck.deadline_save')}</button>
      </div>
    </form>
  )
}
