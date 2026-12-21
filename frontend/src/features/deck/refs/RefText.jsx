// A sentence of a book (a proof of done, a log entry, a condition) with what points at a deliverable made pressable: a pull request number and a commit
// hash open on GitHub, a file path opens the way a path written in the chat does, a command in backticks has a button that copies it, and the number
// of another row (`personal#325`) becomes the link of its title. A number whose repository the sentence does not say stays text (see `refReader.js`).
// `titleOf(id, book)` gives a row's title (or `null`), `onOpenRow(id, book)` opens the row. `defaultRepo` names the repository a bare number is read as
// (a repository of `refRepos.json` or an `owner/repo`). `sessionId` is the tab whose folders a path written without its start is searched from
// (the tab of the chat the screen is over when it is not given). Used by the pages and sheets of Deck.

import React, { useContext, useMemo } from 'react'
import { getSnapshot } from '../../../state/sessions.js'
import { ReplyTabContext } from '../../chat/writtenPath.js'
import RefPart from './RefPart.jsx'
import { readRefs } from './refReader.js'
import './RefText.css'

/** @param {{ text: string, titleOf?: ((id: number, book: string) => string | null) | null, onOpenRow?: ((id: number, book: string) => void) | null, defaultRepo?: string | null, sessionId?: string | null }} props */
export default function RefText({ text, titleOf = null, onOpenRow = null, defaultRepo = null, sessionId = null }) {
  const replyTab = useContext(ReplyTabContext)
  const parts = useMemo(() => readRefs(text, { defaultRepo }), [text, defaultRepo])
  return (
    <ReplyTabContext.Provider value={sessionId ?? replyTab ?? getSnapshot().activeId}>
      {parts.map((part, index) => <RefPart key={index} part={part} titleOf={titleOf} onOpenRow={onOpenRow} />)}
    </ReplyTabContext.Provider>
  )
}
