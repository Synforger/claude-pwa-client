// The head of a project's timeline, "Now": each task that is moving with its next step, and the tasks that wait, each with whom it waits for and the day to look again. A title opens its row over this page.
// Used by `PageTimeline.jsx`.

import { dayText } from '../listFormat.js'
import LevelTag from '../LevelTag.jsx'
import { openRowOnPage } from './pageState.js'

/** @param {{ now: { doing: object[], waiting: object[] }, today: string | null, t: Function }} props */
export default function PageNow({ now, today, t }) {
  if (now.doing.length === 0 && now.waiting.length === 0) return null
  return (
    <li className="deck-page-tl-day deck-page-tl-now" data-testid="deck-page-now">
      <h3>{t('deck.page_now')}</h3>
      <ul>
        {now.doing.map((row) => (
          <li key={row.id} className="deck-page-tl-entry deck-page-tl-doing" data-testid="deck-page-now-doing">
            <div className="deck-page-tl-head">
              <LevelTag level={row.level} />
              <button type="button" className="deck-sheet-open deck-page-tl-title" onClick={() => openRowOnPage(row)}>{row.title}</button>
              <span className="dim">{t(`deck.state_${row.state}`)}</span>
            </div>
            {row.next_step && <p>{t('deck.page_next_step', { text: row.next_step })}</p>}
          </li>
        ))}
        {now.waiting.length > 0 && (
          <li className="deck-page-tl-entry deck-page-tl-waiting" data-testid="deck-page-now-waiting">
            <div className="deck-page-tl-head"><b>{t('deck.page_now_waiting', { count: now.waiting.length })}</b></div>
            <p>
              {now.waiting.map((row, at) => (
                <span key={row.id}>
                  {at > 0 && ' · '}
                  <button type="button" className="deck-page-link" onClick={() => openRowOnPage(row)}>{row.title}</button>
                  {row.waiting_on ? ` ${t('deck.page_now_waits_for', { who: row.waiting_on })}` : ''}
                  {row.next_check ? ` (${dayText(row.next_check, today)})` : ''}
                </span>
              ))}
            </p>
          </li>
        )}
      </ul>
    </li>
  )
}
