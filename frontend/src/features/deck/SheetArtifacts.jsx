// The deliverables of an open sheet: what the work of the row made (a PR, a commit, a path, a command, a web address), each once as the pressable link it is drawn as everywhere (`refs/RefPart.jsx`), found in the
// proof of done, the deliverable, the next step, the answer and the work done on the row. None, no section. Used by `ItemSheet.jsx`.

import { ReplyTabContext } from '../chat/writtenPath.js'
import { getSnapshot } from '../../state/sessions.js'
import RefPart from './refs/RefPart.jsx'
import { artifactsOf, labelOf, sentencesOf } from './sheetArtifacts.js'

/** @param {{ item: object, record: { log: object[], notes: object[] }, t: Function }} props */
export default function SheetArtifacts({ item, record, t }) {
  const parts = artifactsOf(sentencesOf(item, record))
  if (parts.length === 0) return null
  return (
    <section className="deck-sheet-artifacts" aria-label={t('deck.sheet_artifacts_title')} data-testid="deck-sheet-artifacts">
      <h3>{t('deck.sheet_artifacts_title')}</h3>
      <ReplyTabContext.Provider value={getSnapshot().activeId}>
        <ul>
          {parts.map((part) => <li key={`${part.kind}:${part.url ?? part.path ?? part.text}`} data-testid="deck-sheet-artifact" data-kind={part.kind}><RefPart part={{ ...part, text: labelOf(part) }} titleOf={null} onOpenRow={null} /></li>)}
        </ul>
      </ReplyTabContext.Provider>
    </section>
  )
}
