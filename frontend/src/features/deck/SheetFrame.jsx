// The frame of the sheet: it comes over the Deck screen, as a plate at the right on a wide screen and as a full-screen plate from the foot on a narrow one. It is shut by its ×, by a press
// outside it and by Escape (which shuts only the sheet, not the Deck screen under it), and what is inside it slides up and down while its foot (the field to talk in) stays. Used by `DeckSheet.jsx`.

import { closeSheet } from './sheetState.js'
import { useDialogEscape } from './useDialogEscape.js'
import './Sheet.css'

/** @param {{ title: string, head: import('react').ReactNode, foot?: import('react').ReactNode, t: Function, children: import('react').ReactNode }} props `head` stands beside the ×; `children` slide; `foot` stays under them */
export default function SheetFrame({ title, head, foot = null, t, children }) {
  useDialogEscape(closeSheet)
  return (
    <div className="deck-sheet-overlay" onClick={(event) => event.target === event.currentTarget && closeSheet()} data-testid="deck-sheet-overlay">
      <aside className="deck-sheet" role="dialog" aria-modal="true" aria-label={title} data-testid="deck-sheet">
        <header className="deck-sheet-head">
          <div className="deck-sheet-headline">{head}</div>
          <button type="button" className="deck-sheet-close" onClick={closeSheet} aria-label={t('common.close')} data-testid="deck-sheet-close">✕</button>
        </header>
        <div className="deck-sheet-body" data-testid="deck-sheet-body">{children}</div>
        {foot}
      </aside>
    </div>
  )
}
