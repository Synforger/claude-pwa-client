// The names the screen writes for the agents of a tier id. The first part of a tier id (`<agent id>:<tier>`) is the id the settings of the machine that keeps the row
// give an agent, and that id is nothing to the operator: the backend gives the table of its agents' names (`agents`: the `display_name` of each) with every picture of Deck,
// and the other machines' tables with them (`peer_agents`, by machine: an id is that machine's own, so a row of another machine is named by that machine's table).
// A name is looked up in the table of the machine the row is from, then in this machine's, then in the other machines'; an id none of them holds is never written as it is:
// the screen says it does not know the agent, and the id is kept in the console once, so that the settings can be mended. No screen, no request.

import { tRaw } from '../../i18n/t.js'

/** @type {Record<string, string>} this machine's table */
let own = {}
/** @type {Record<string, Record<string, string>>} the other machines', by machine */
let theirs = {}
let ownMachine = ''
let ownMachineShown = ''
/** @type {Record<string, string>} the names the other machines gave for themselves, by machine */
let machineShown = {}
const reported = new Set()

const isRecord = (value) => !!value && typeof value === 'object' && !Array.isArray(value)
const tableOf = (value) => (isRecord(value) ? Object.fromEntries(Object.entries(value).filter(([id, name]) => id !== '' && typeof name === 'string' && name.trim() !== '')) : {})

/** Take in the tables an answer carries (`agents`, `peer_agents`, `machine`); an answer without them (an older backend) leaves what is known. */
export function takeAgentNames(response) {
  if (!isRecord(response)) return
  if (isRecord(response.agents)) own = tableOf(response.agents)
  if (isRecord(response.peer_agents)) theirs = Object.fromEntries(Object.entries(response.peer_agents).map(([machine, table]) => [machine, tableOf(table)]))
  if (typeof response.machine === 'string' && response.machine !== '') ownMachine = response.machine
  if (typeof response.machine_display_name === 'string' && response.machine_display_name.trim() !== '') ownMachineShown = response.machine_display_name.trim()
  if (isRecord(response.peer_machine_names)) machineShown = tableOf(response.peer_machine_names)
}

/** Forget every table (a test starts from the same place). */
export function resetAgentNames() {
  own = {}
  theirs = {}
  ownMachine = ''
  ownMachineShown = ''
  machineShown = {}
  reported.clear()
}

/**
 * The name the operator reads for a machine: what its settings give it (`machine_display_name`; this machine's own, the other machines' as each gave it), else the machine's name itself
 * (a version of the other machine that gave none, an answer before this one). No id is turned into a made-up word.
 * @param {string | null | undefined} machine the machine's name (`machine_name`); none (null) is this machine
 */
export function machineLabel(machine) {
  if (!machine || machine === ownMachine) return ownMachineShown || ownMachine
  return machineShown[machine] || machine
}

/** The agents the tables hold, `{ id, name }` for each, this machine's first. */
export function knownAgents() {
  const seen = new Map()
  for (const table of [own, ...Object.values(theirs)]) for (const [id, name] of Object.entries(table)) if (!seen.has(id)) seen.set(id, name)
  return [...seen].map(([id, name]) => ({ id, name }))
}

/**
 * The name of the agent `id` as the screen writes it.
 * @param {string} id the agent's id (the first part of a tier id)
 * @param {{ machine?: string | null }} [options] the machine the row is from, null (or none) for this machine's
 */
export function agentName(id, { machine = null } = {}) {
  const tables = machine ? [theirs[machine], own, ...Object.values(theirs)] : [own, ...Object.values(theirs)]
  for (const table of tables) if (table && table[id]) return table[id]
  if (!reported.has(id)) {
    reported.add(id)
    console.warn(`deck: no name is known for the agent id "${id}"${machine ? ` (a row of the machine ${machine})` : ''}`)
  }
  return tRaw('deck.agent_unknown')
}
