// The note the "?" of a screen opens: a title, then rows of "the thing | what it says". Every screen of Deck hands it its rows (helpRows.js), so
// the help looks the same wherever it is opened. It is a `deck-list` for the colours of the name tags it draws. It takes the whole row of the bar it stands in (a wrapping row), under the bar's lines.

import LevelTag from './LevelTag.jsx'
import './Help.css'

const LEVELS = ['goal', 'project', 'task', 'subtask']

/** @param {{ t: Function, screen: string, rows: import('./helpRows.js').HelpRow[] }} props `screen` names the screen the rows are for */
export default function HelpPanel({ t, screen, rows }) {
  return (
    <section className="deck-help deck-list" role="note" aria-label={t('deck.help')} data-testid="deck-help-panel" data-screen={screen}>
      <strong className="deck-help-title">{t('deck.help')}</strong>
      <dl className="deck-help-rows">
        {rows.map((row) => (
          <div key={row.id} className="deck-help-row" data-testid="deck-help-row" data-section={row.id}>
            <dt>{row.title}</dt>
            <dd>
              {row.tags && LEVELS.map((level) => <LevelTag key={level} level={level} />)}
              {row.lines ? row.lines.map((line, place) => (
                <p key={line} className="deck-help-line" data-testid="deck-help-line">
                  {LEVELS[place] && <LevelTag level={LEVELS[place]} />}
                  {line}
                </p>
              )) : row.body}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
