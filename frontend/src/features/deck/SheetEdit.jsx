// The form of the sheet of a row: the fields the operator may write (`sheetEdit.js`), the deadline with whom it was promised to, and the state. "Save" sends what differs
// from the row: the fields to the door of changes, then the move of the state to the door of states; a refusal of either stays on the form with its reasons. Used by `ItemSheet.jsx`.

import { useState } from 'react'
import { patchItem, postState } from './deckApi.js'
import { labelOr } from './labelOr.js'
import { readBoard } from './boardReader.js'
import { failureCodes } from './rowWrite.js'
import { DAY, HEALTH, HEALTH_CHOICES, LINE, LIST, MOVE_STATES, NUMBER, TEXT, editFieldsOf, editRequest, hasEstimateBelow, typedFrom } from './sheetEdit.js'

const INPUT_TYPES = { [DAY]: 'date', [NUMBER]: 'number' }

function Field({ name, children }) {
  return <label className="deck-sheet-edit-field" data-testid="deck-sheet-edit-field" data-field={name}>{children}</label>
}

function Control({ field, typed, set, t }) {
  const { key, kind } = field
  const label = <span>{t(`deck.sheet_f_${key}`)}</span>
  const bind = { value: typed[key], onChange: (event) => set(key, event.target.value), 'data-testid': `deck-sheet-edit-${key}` }
  if (kind === TEXT || kind === LIST) return <Field name={key}>{label}<textarea rows={kind === LIST ? 3 : 2} {...bind} />{kind === LIST && <small>{t('deck.sheet_edit_list_hint')}</small>}</Field>
  if (kind === HEALTH) {
    return (
      <Field name={key}>{label}
        <select {...bind}><option value="">{t('deck.proposal_none')}</option>{HEALTH_CHOICES.map((value) => <option key={value} value={value}>{t(`deck.health_${value}`)}</option>)}</select>
      </Field>
    )
  }
  return <Field name={key}>{label}<input type={INPUT_TYPES[kind] ?? 'text'} step={kind === NUMBER ? 'any' : undefined} {...bind} /></Field>
}

/** @param {{ item: object, rows: object[], t: Function, onDone: () => void }} props `rows` are the rows of the book of `item`; `onDone` leaves the form (after a save, or on "Back") */
export default function SheetEdit({ item, rows, t, onDone }) {
  const [typed, setTyped] = useState(() => typedFrom(item))
  const [codes, setCodes] = useState([])
  const [isWriting, setIsWriting] = useState(false)
  const set = (key, value) => setTyped((was) => ({ ...was, [key]: value }))
  const fields = editFieldsOf(item, rows)
  const isSummed = hasEstimateBelow(item, rows)

  async function save(event) {
    event.preventDefault()
    const { changes, move, problems } = editRequest(item, typed, rows)
    if (problems.length > 0) return setCodes(problems)
    setIsWriting(true)
    try {
      if (Object.keys(changes).length > 0) await patchItem({ book: item.book, id: item.id, changes })
      if (move) await postState({ book: item.book, id: item.id, ...move })
      setCodes([])
      readBoard()
      onDone()
    } catch (error) {
      setCodes(failureCodes(error))
      readBoard()
    } finally {
      setIsWriting(false)
    }
  }

  const needsReason = typed.state === 'cancelled' && typed.state !== item.state
  const needsEvidence = typed.state === 'done' && typed.state !== item.state
  return (
    <form className="deck-sheet-edit" onSubmit={save} data-testid="deck-sheet-edit">
      <Field name="state">
        <span>{t('deck.sheet_f_state')}</span>
        <select value={typed.state} onChange={(event) => set('state', event.target.value)} data-testid="deck-sheet-edit-state">
          {!MOVE_STATES.includes(item.state) && <option value={item.state}>{t(`deck.state_${item.state}`)}</option>}
          {MOVE_STATES.map((value) => <option key={value} value={value}>{t(`deck.state_${value}`)}</option>)}
        </select>
      </Field>
      {needsReason && <Field name="reason"><span>{t('deck.sheet_edit_reason')}</span><input type="text" value={typed.reason} onChange={(event) => set('reason', event.target.value)} data-testid="deck-sheet-edit-reason" /></Field>}
      {needsEvidence && <Field name="evidence"><span>{t('deck.sheet_edit_evidence')}</span><textarea rows={2} value={typed.evidence} onChange={(event) => set('evidence', event.target.value)} data-testid="deck-sheet-edit-evidence" /></Field>}
      {fields.filter(({ key }) => key === 'title').map((field) => <Control key={field.key} field={field} typed={typed} set={set} t={t} />)}
      <Field name="deadline"><span>{t('deck.sheet_f_deadline')}</span><input type="date" value={typed.deadline} onChange={(event) => set('deadline', event.target.value)} data-testid="deck-sheet-edit-deadline" /></Field>
      <Field name="deadline_with"><span>{t('deck.deadline_who')}</span><input type="text" value={typed.deadline_with} placeholder={t('deck.deadline_who_hint')} onChange={(event) => set('deadline_with', event.target.value)} data-testid="deck-sheet-edit-deadline-with" /></Field>
      {fields.filter(({ key }) => key !== 'title').map((field) => <Control key={field.key} field={field} typed={typed} set={set} t={t} />)}
      {isSummed && <p className="dim" data-testid="deck-sheet-edit-summed">{t('deck.sheet_edit_estimate_summed')}</p>}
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
