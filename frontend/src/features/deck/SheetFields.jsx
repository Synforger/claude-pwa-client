// The fields of a sheet, read: each with its name and its lines, a field with nothing in it as "none". A sentence goes through `RefLine`, so what the work made in it can be pressed. Used by `ItemSheet.jsx` and `EventSheet.jsx`.

import RefLine from './RefLine.jsx'

/** @param {{ fields: import('./sheetFields.js').SheetField[], t: Function, titleOf?: (id: number) => string | null, onOpenRow?: (id: number) => void }} props `titleOf` and `onOpenRow` are for the sentences of a row (the event's have none) */
export default function SheetFields({ fields, t, titleOf, onOpenRow }) {
  return (
    <dl className="deck-sheet-fields" data-testid="deck-sheet-fields">
      {fields.map(({ key, lines, scroll }) => (
        <div key={key} className="deck-sheet-field" data-testid="deck-sheet-field" data-field={key} data-empty={lines.length === 0 ? '1' : undefined}>
          <dt>{t(`deck.sheet_f_${key}`)}</dt>
          <dd data-scroll={scroll && lines.length > 0 ? '1' : undefined}>
            {lines.length === 0 ? <span className="deck-sheet-none">{t('deck.proposal_none')}</span> : lines.map((line, at) => (
              <p key={at}>{typeof line === 'string' ? <RefLine text={line} titleOf={titleOf} onOpenRow={onOpenRow} /> : <a href={line.href} {...(line.external === false ? {} : { target: '_blank', rel: 'noopener noreferrer' })} data-testid="deck-sheet-link">{line.text}</a>}</p>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  )
}
