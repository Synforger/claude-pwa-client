// The round "?" at the right of the bar of a screen, which opens and shuts that screen's help (HelpPanel.jsx).

import './Help.css'

/** @param {{ t: Function, open: boolean, onToggle: () => void, testId: string }} props */
export default function HelpButton({ t, open, onToggle, testId }) {
  return <button type="button" className="deck-help-button" aria-expanded={open} aria-label={t('deck.help')} title={t('deck.help')} onClick={onToggle} data-testid={testId}>?</button>
}
