// The history of a row in its sheet (the way it came to be as it is): a line for each thing that happened, oldest first, with the time and who did it, and among them the
// entries of the row's `log.md` (what happened, what was decided, the next step), marked as the log's. Used by `ItemSheet.jsx`.

import { recordLines } from './recordLines.js'
import { useRecord } from './useRecord.js'

/** @param {{ item: object, titleOf: (id: number | null) => string | null, t: Function }} props */
export default function SheetRecord({ item, titleOf, t }) {
  const { status, events, log } = useRecord({ book: item.book, id: item.id }, item.updated_at)
  const lines = recordLines(events, { t, titleOf, log })
  return (
    <section className="deck-sheet-record" aria-label={t('deck.sheet_record_title')} data-testid="deck-sheet-record">
      <h3>{t('deck.sheet_record_title')}</h3>
      {status === 'loading' && <p className="dim">{t('deck.loading')}</p>}
      {status === 'failed' && <p className="deck-sheet-failed" role="alert" data-testid="deck-sheet-record-failed">{t('deck.sheet_record_failed')}</p>}
      {status === 'ready' && lines.length === 0 && <p className="dim">{t('deck.sheet_record_empty')}</p>}
      <ol className="deck-sheet-record-lines">
        {lines.map((line) => (
          <li key={line.id} data-testid="deck-sheet-record-line" data-source={line.source}>
            <time>{line.time}</time>
            <span className="deck-sheet-record-who">{line.who}</span>
            {line.source === 'log' ? (
              <span className="deck-sheet-record-what deck-sheet-record-log">
                {line.parts.map((part) => (
                  <span key={part.name} className="deck-sheet-record-part" data-part={part.name}>
                    {part.label && <b>{part.label}</b>}
                    {part.text}
                  </span>
                ))}
              </span>
            ) : (
              <span className="deck-sheet-record-what">{line.what}</span>
            )}
          </li>
        ))}
      </ol>
    </section>
  )
}
