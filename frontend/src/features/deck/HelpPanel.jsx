// The note the "?" of a screen opens: a title, then rows of "the thing | what it says". Every screen of Deck hands it its rows (helpRows.js), so
// the help looks the same wherever it is opened. It is a `deck-list` for the colours of the name tags it draws. It takes the whole row of the bar it stands in (a wrapping row), under the bar's lines.

import LevelTag from './LevelTag.jsx'
import './Help.css'

/** The levels that have a name tag, in the order the table of definitions lists them (its sixth line, the label, has none). */
const LEVELS = ['goal', 'milestone', 'project', 'task', 'subtask']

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
              {row.table ? (
                <table className="deck-help-table" data-testid="deck-help-table">
                  <thead><tr>{row.table.head.map((head) => <th key={head} scope="col">{head}</th>)}</tr></thead>
                  <tbody>
                    {row.table.lines.map(([name, definition, closer], place) => (
                      <tr key={name} data-testid="deck-help-line">
                        <th scope="row">{LEVELS[place] ? <LevelTag level={LEVELS[place]} /> : <span className="deck-tag">{name}</span>}</th>
                        <td>{definition}</td>
                        <td>{closer}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : row.body}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
