// The heading that sets one machine's rows apart from the other's in a list that holds both: "your turn", the proposals, the list and the kanban put each machine's rows under the
// machine's name (as the operator reads it: `machine_display_name` of its settings, else `machine_name`) when the machine step of the split is "all" and another machine is named. The gantt and the calendar draw all rows by one rule
// and keep the machine as the tag of a row. No request.

import { useDisplay } from './displayState.js'
import { useSplit } from './splitState.js'
import { machineLabel } from './agentNames.js'
import { ALL, machineChoice } from './splitScope.js'

/**
 * Whether the headings show and the order the machines stand in: this machine first and then the others in the order the configuration names them, or the others first and this one last (the face's choice).
 * @param {string[]} names the other machines the configuration names (`peers.machines`)
 * @returns {{ show: boolean, order: (string | null)[] }} `null` stands for this machine
 */
export function useMachineHeadings(names) {
  const { split } = useSplit()
  const { machineOrder } = useDisplay()
  return { show: names.length > 0 && machineChoice(split, names) === ALL, order: machineOrder === 'last' ? [...names, null] : [null, ...names] }
}

/**
 * Rows grouped by the machine they are of, in `order`, a group only when it has a row.
 * @template T
 * @param {T[]} list
 * @param {(item: T) => string | null | undefined} machineOf the machine a row is of, none for this machine's
 * @param {(string | null)[]} order
 * @returns {{ machine: string | null, items: T[] }[]}
 */
export function groupByMachine(list, machineOf, order) {
  return order
    .map((machine) => ({ machine, items: list.filter((item) => (machineOf(item) || null) === machine) }))
    .filter((group) => group.items.length > 0)
}

/** @param {{ machine: string | null, t: Function }} props `machine` is the other machine's name, null for this machine (which is named by its own settings) */
export default function MachineHeading({ machine, t }) {
  const name = machineLabel(machine) || t('deck.split_here')
  return <h3 className="deck-machine-heading" data-testid="deck-machine-heading" data-machine={machine || ''}>{name}</h3>
}
