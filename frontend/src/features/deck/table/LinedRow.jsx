// One line of the table with the area of lanes at its left: a thin line for each heading the line stands under, in the colour of the heading's kind, starting at the heading's own line and ending at the last line under it.
// The lines a row has under it (its requests, the list a count opened) stand in the same body, so a lane runs through them. A table with no headings has no area.

/** @param {{ lanes: import('./laneRows.js').Lane[], count: number, children: import('react').ReactNode }} props `count` is the number of lanes the whole table has, so every line keeps the same width */
export default function LinedRow({ lanes, count, children }) {
  return (
    <div className="deck-table-lined" data-testid="deck-table-lined">
      {count > 0 && (
        <div className="deck-table-lanes" aria-hidden="true">
          {Array.from({ length: count }, (_, at) => {
            const lane = lanes[at]
            return <i key={at} className={lane ? `deck-table-lane deck-table-lane-${lane.group}${lane.start ? ' deck-table-lane-start' : ''}${lane.end ? ' deck-table-lane-end' : ''}` : 'deck-table-lane deck-table-lane-off'} />
          })}
        </div>
      )}
      <div className="deck-table-lined-body">{children}</div>
    </div>
  )
}
