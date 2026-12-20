// The fields of a sheet, read: each with its name and its lines, a field with nothing in it as "none". Used by `ItemSheet.jsx` and `EventSheet.jsx`.

/** @param {{ fields: import('./sheetFields.js').SheetField[], t: Function }} props */
export default function SheetFields({ fields, t }) {
  return (
    <dl className="deck-sheet-fields" data-testid="deck-sheet-fields">
      {fields.map(({ key, lines, scroll }) => (
        <div key={key} className="deck-sheet-field" data-testid="deck-sheet-field" data-field={key} data-empty={lines.length === 0 ? '1' : undefined}>
          <dt>{t(`deck.sheet_f_${key}`)}</dt>
          <dd data-scroll={scroll && lines.length > 0 ? '1' : undefined}>
            {lines.length === 0 ? <span className="deck-sheet-none">{t('deck.proposal_none')}</span> : lines.map((line, at) => (
              <p key={at}>{typeof line === 'string' ? line : <a href={line.href} {...(line.external === false ? {} : { target: '_blank', rel: 'noopener noreferrer' })} data-testid="deck-sheet-link">{line.text}</a>}</p>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  )
}
