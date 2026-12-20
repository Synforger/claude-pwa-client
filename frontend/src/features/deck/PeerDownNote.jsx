// One line for each other machine that gave no picture of its Deck this time: it sleeps (with the time it was last seen), or its backend does
// not answer, or it answers without the picture. Its rows are not shown while it does not answer, so the line says why they are gone. Used by
// "your turn" and the list.

import { machineLabel } from './agentNames.js'
import { peerDownText } from './peerDownText.js'

/** @param {{ down: Record<string, { reason: string, last_seen: string | null }>, t: Function }} props */
export default function PeerDownNote({ down, t }) {
  const machines = Object.keys(down)
  if (machines.length === 0) return null
  return (
    <div className="deck-peer-down" data-testid="deck-peer-down">
      {machines.map((machine) => (
        <p key={machine} className="deck-peer-down-line" role="status" data-testid="deck-peer-down-line" data-machine={machine} data-reason={down[machine].reason}>
          {peerDownText(machineLabel(machine), down[machine], t)}
        </p>
      ))}
    </div>
  )
}
