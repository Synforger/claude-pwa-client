// The window that opens when a card is dropped on another project's band: a card moves only between the columns of its own project's band,
// because moving it would change its parent. Nothing is written.

import { useDialogEscape } from './useDialogEscape.js'

/** @param {{ card: import('./kanbanData.js').KanbanCard, fromTitle: string, toTitle: string, onClose: () => void, t: Function }} props */
export default function KanbanElsewhereDialog({ card, fromTitle, toTitle, onClose, t }) {
  useDialogEscape(onClose)
  return (
    <div className="deck-kanban-overlay" data-testid="deck-kanban-overlay">
      <div className="deck-kanban-dialog" role="dialog" aria-modal="true" aria-labelledby="deck-kanban-dialog-title" data-testid="deck-kanban-elsewhere">
        <div className="deck-kanban-dialog-head">
          <strong id="deck-kanban-dialog-title">{t('deck.kanban_move_title', { title: card.item.title })}</strong>
          <span className="dim" data-testid="deck-kanban-move-path">{fromTitle} → {toTitle}</span>
        </div>
        <ul className="deck-kanban-reasons">
          <li><strong>{t('deck.kanban_elsewhere')}</strong> — {t('deck.kanban_elsewhere_why')}</li>
          <li>{t('deck.kanban_elsewhere_bands')}</li>
        </ul>
        <div className="deck-kanban-dialog-foot">
          <button type="button" className="deck-choice" onClick={onClose} data-testid="deck-kanban-back">{t('deck.kanban_back')}</button>
        </div>
      </div>
    </div>
  )
}
