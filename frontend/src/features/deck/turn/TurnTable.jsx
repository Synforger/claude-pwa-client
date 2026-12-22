// The table of one group of "your turn" (the questions, the dos, the rows answered, the looks): the rows under the headings the face stacks, in the order it stacks, with a line of column names over them (a press on a
// name puts the rows in that order) and, when other machines' rows are shown, each machine's rows under its name. The headings, the folds and the cells of the places are the task table's; the row itself is what the
// screen draws for it (`renderRow`, the row of a question, a do, an answer or a look). A narrow screen draws each row as a card, the cells with their names.

import { useMemo, useRef } from 'react'
import { chooseDisplay } from '../displayState.js'
import MachineHeading, { groupByMachine } from '../MachineHeading.jsx'
import TableBody from '../table/TableBody.jsx'
import { TableContext } from '../table/TableContext.js'
import TableHead from '../table/TableHead.jsx'
import { pressHeading } from '../table/tableSort.js'
import { headingDepth, laneWidthPx } from '../table/laneRows.js'
import { TURN_COLUMN_WIDTH, columnsFromPx, templateOf } from '../table/tableWidth.js'
import { useHeadingFolds } from '../table/useHeadingFolds.js'
import '../table/Table.css'
import { buildTurnNodes } from './turnRows.js'
import { TURN_PRESSABLE } from './turnShape.js'

/**
 * @param {{ name: string, title: string | null, sources: object[], display: { turnGroup: string[], turnSort: object[] }, columns: string[], resolver: object, tabs: Record<string, object>, today: string | null, wide: boolean,
 *   headings: { show: boolean, order: (string | null)[] }, head?: boolean, renderRow: (row: object) => import('react').ReactNode, t: Function }} props
 *   `columns` are the columns after the title (`go` last, but for the table of the questions), `sources` what waits (`turnRowOf` makes a row of each), `head` whether the line of column names stands over the rows, `title` the small heading with the count over the table (null where the switch above already names the group and counts it: the questions, the dos)
 */
export default function TurnTable({ name, title, sources, display, columns, resolver, tabs, today, wide, headings, head = true, renderRow, t }) {
  const containerRef = useRef(null)
  const folds = useHeadingFolds(containerRef)
  const parts = useMemo(
    () => (headings.show ? groupByMachine(sources, (source) => source.entry.item.machine, headings.order) : [{ machine: null, items: sources }]),
    [sources, headings.show, headings.order],
  )
  const built = useMemo(
    () => parts.map(({ machine, items }) => ({ machine, ...buildTurnNodes({ sources: items, resolver, tabs, groups: display.turnGroup, sort: display.turnSort, today, root: `h:${name}:${machine ?? ''}` }) })),
    [parts, resolver, tabs, display.turnGroup, display.turnSort, today, name],
  )
  const laneCount = Math.max(0, ...built.map(({ nodes }) => headingDepth(nodes)))
  const context = useMemo(
    () => ({ t, today, withAgent: false, wayOf: resolver.chainOf, shut: folds.shut, toggle: folds.toggle, jump: folds.jump, renderLine: (line) => renderRow(line.row) }),
    [t, today, resolver.chainOf, folds.shut, folds.toggle, folds.jump, renderRow],
  )
  return (
    <section className="deck-group" ref={containerRef} data-testid={`deck-group-${name}`}>
      {title && <div className="deck-group-title">{title} ({sources.length})</div>}
      <TableContext.Provider value={context}>
        <div className="deck-table-frame">
        <div className={`deck-table deck-turn-table${wide ? '' : ' deck-table-narrow'}`} style={{ '--deck-table-template': templateOf(columns, TURN_COLUMN_WIDTH), '--deck-table-min': `${columnsFromPx(columns, TURN_COLUMN_WIDTH, laneCount)}px`, '--deck-lane-width': `${laneWidthPx(laneCount)}px` }} data-testid="deck-turn-table">
          {wide && head && <TableHead columns={columns} rowKind="turn" sort={display.turnSort} sortable={TURN_PRESSABLE} onPress={(column) => chooseDisplay({ turnSort: pressHeading(display.turnSort, column) })} t={t} />}
          {built.map(({ machine, nodes }) => [
            headings.show && <MachineHeading key={`heading-${machine ?? ''}`} machine={machine} t={t} />,
            <TableBody key={`body-${machine ?? ''}`} nodes={nodes} columns={columns} laneCount={laneCount} />,
          ])}
        </div>
        </div>
      </TableContext.Provider>
    </section>
  )
}
