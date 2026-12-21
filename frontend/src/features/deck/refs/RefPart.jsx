// One part of a sentence read by `readRefs`, drawn: text as it is, a pull request / commit / web address as a link that opens in the
// browser, a path as the link the chat draws (it opens the file in the client's own way), a command with its copy button, and a row of a
// book as the link of its title. Used by `RefText.jsx`.

import React from 'react'
import { openInBrowser } from '../../../_common/externalBrowser.js'
import RelativeFileLink from '../../chat/RelativeFileLink.jsx'
import { openLinkedPath } from '../../file-preview/openPath.js'
import RefCommand from './RefCommand.jsx'

const isHostPath = (path) => path.startsWith('~/') || path.startsWith('/')
const openFile = (path) => { openLinkedPath(path) }
// A part sits inside a row or a sheet that a press opens; a press on the link is only the link's.
const stop = (event) => event.stopPropagation()

function WebRef({ part }) {
  const open = (event) => {
    event.preventDefault()
    event.stopPropagation()
    openInBrowser(part.url)
  }
  return <a className={`deck-ref deck-ref-${part.kind}`} href={part.url} target="_blank" rel="noreferrer" onClick={open}>{part.text}</a>
}

function PathRef({ part }) {
  const link = isHostPath(part.path)
    ? <span className="file-link" onClick={() => openFile(part.path)}>{part.text}</span>
    : <RelativeFileLink written={part.path} onOpenFile={openFile}>{part.text}</RelativeFileLink>
  return <span className="deck-ref-path" onClick={stop}>{link}</span>
}

/** A row's number as its title when the screen can give one (and can open it); the number as written when it cannot. */
function RowRef({ part, titleOf, onOpenRow }) {
  const title = titleOf?.(part.id, part.book) ?? null
  if (title === null || !onOpenRow) return <>{part.text}</>
  const open = (event) => {
    event.stopPropagation()
    onOpenRow(part.id, part.book)
  }
  return <button type="button" className="deck-ref deck-ref-row" onClick={open}>{title}</button>
}

/** @param {{ part: ReturnType<import('./refReader.js').readRefs>[number], titleOf: Function | null, onOpenRow: Function | null }} props */
export default function RefPart({ part, titleOf, onOpenRow }) {
  switch (part.kind) {
    case 'pr':
    case 'commit':
    case 'url': return <WebRef part={part} />
    case 'path': return <PathRef part={part} />
    case 'command': return <RefCommand text={part.text} />
    case 'code': return <code className="deck-ref-code">{part.text}</code>
    case 'row': return <RowRef part={part} titleOf={titleOf} onOpenRow={onOpenRow} />
    default: return <>{part.text}</>
  }
}
