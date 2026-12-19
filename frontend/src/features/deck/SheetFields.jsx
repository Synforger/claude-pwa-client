// The fields of a sheet, read: each with its name and its lines, a field with nothing in it as "none". Used by `ItemSheet.jsx` and `EventSheet.jsx`.

/** @param {{ fields: import('./sheetFields.js').SheetField[], t: Function }} props */
export default function SheetFields({ fields, t }) {
  return (
    <dl className="deck-sheet-fields" data-testid="deck-sheet-fields">
      {fields.map(({ key, lines }) => (
        <div key={key} className="deck-sheet-field" data-testid="deck-sheet-field" data-field={key} data-empty={lines.length === 0 ? '1' : undefined}>
          <dt>{t(`deck.sheet_f_${key}`)}</dt>
          <dd>
            {lines.length === 0 ? <span className="deck-sheet-none">{t('deck.proposal_none')}</span> : lines.map((line, at) => <p key={at}>{line}</p>)}
          </dd>
        </div>
      ))}
    </dl>
  )
}
