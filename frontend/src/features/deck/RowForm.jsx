// The four things a question is asked with, read from the top in the order the operator thinks in when the card is opened: what happened since they last
// touched it, how things stand now, what each candidate would do, and the recommendation with its reason. Every part comes from the row
// (`yourTurnRow.js`); a question asked before there was a form has none of them and draws nothing here (its drawer is as it was). Used by `RowDrawer.jsx`.

function Part({ name, title, children }) {
  return (
    <section className="deck-turn-form-part" data-testid={`deck-form-${name}`}>
      <h4 className="deck-turn-form-title">{title}</h4>
      {children}
    </section>
  )
}

/** @param {{ row: object, t: Function }} props */
export default function RowForm({ row, t }) {
  if (!row.hasForm) return null
  return (
    <div className="deck-turn-form" data-testid="deck-row-form">
      {row.sinceLast && <Part name="since-last" title={t('deck.turn_f_since_last')}><p className="deck-turn-form-text">{row.sinceLast}</p></Part>}
      {row.nowState && <Part name="now" title={t('deck.turn_f_now')}><p className="deck-turn-form-text">{row.nowState}</p></Part>}
      {row.candidates.length > 0 && (
        <Part name="outcomes" title={t('deck.turn_f_outcomes')}>
          <ul className="deck-turn-form-outcomes">
            {row.candidates.map((candidate, place) => (
              <li key={candidate} className={candidate === row.recommendation ? 'deck-turn-form-recommended' : undefined} data-testid="deck-form-outcome">
                <span className="deck-turn-candidate">{candidate}</span>
                {row.outcomes[place] && <span className="deck-turn-form-text">{row.outcomes[place]}</span>}
              </li>
            ))}
          </ul>
        </Part>
      )}
      {(row.recommendation || row.conclusion) && (
        <Part name="recommendation" title={t('deck.turn_f_recommendation')}>
          {row.recommendation && <p className="deck-turn-form-text deck-turn-form-pick">{row.recommendation}</p>}
          {row.conclusion && <p className="deck-turn-form-text">{row.conclusion}</p>}
        </Part>
      )}
    </div>
  )
}
