// The head of a page turned into a form by its "✎": the fields the head reads (`keys`, of the row's level), written with the controls of the sheet's form, and saved the way the sheet saves
// (`useItemSave.js`). Used by `PageHead.jsx`.

import { useState } from 'react'
import { Control } from '../SheetEdit.jsx'
import { editFieldsOf, typedFrom } from '../sheetEdit.js'
import { labelOr } from '../labelOr.js'
import { useItemSave } from '../useItemSave.js'

/** @param {{ item: object, rows: object[], keys: string[], t: Function, onDone: () => void }} props `keys` are the fields to write, in the order of the head */
export default function PageHeadEdit({ item, rows, keys, t, onDone }) {
  const [typed, setTyped] = useState(() => typedFrom(item))
  const { codes, isWriting, save } = useItemSave({ item, rows, onDone })
  const set = (key, value) => setTyped((was) => ({ ...was, [key]: value }))
  const fields = keys.map((key) => editFieldsOf(item, rows).find((field) => field.key === key)).filter(Boolean)
  return (
    <form className="deck-sheet-edit deck-page-edit" onSubmit={(event) => { event.preventDefault(); save(typed) }} data-testid="deck-page-edit">
      {fields.map((field) => <Control key={field.key} field={field} typed={typed} set={set} t={t} />)}
      {codes.length > 0 && (
        <ul className="deck-row-refused" role="alert" data-testid="deck-page-refused">
          {codes.map((code) => <li key={code}>{labelOr(t, `deck.refusal_${code}`, t('deck.refusal_other', { code }))}</li>)}
        </ul>
      )}
      <div className="deck-sheet-edit-foot">
        <button type="button" className="deck-choice" onClick={onDone} data-testid="deck-page-edit-back">{t('deck.write_back')}</button>
        <button type="submit" className="deck-choice deck-row-submit" disabled={isWriting} data-testid="deck-page-edit-save">{t('deck.deadline_save')}</button>
      </div>
    </form>
  )
}
