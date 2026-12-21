// What "Save" of a form of a row does, for the sheet and for the head of a page alike: the fields that differ go to the door of changes, then the move of the state to the door of states,
// and the board is read again. A refusal of either stays on the form with its codes (`failureCodes`). Used by `SheetEdit.jsx` and `pages/PageHeadEdit.jsx`.

import { useState } from 'react'
import { patchItem, postState } from './deckApi.js'
import { readBoard } from './boardReader.js'
import { failureCodes } from './rowWrite.js'
import { editRequest } from './sheetEdit.js'

/**
 * @param {{ item: object, rows: object[], onDone: () => void }} row `rows` are the rows of the book of `item`; `onDone` runs after a save that went in
 * @returns {{ codes: string[], isWriting: boolean, save: (typed: ReturnType<typeof import('./sheetEdit.js').typedFrom>) => Promise<void> }}
 */
export function useItemSave({ item, rows, onDone }) {
  const [codes, setCodes] = useState([])
  const [isWriting, setIsWriting] = useState(false)

  async function save(typed) {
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

  return { codes, isWriting, save }
}
