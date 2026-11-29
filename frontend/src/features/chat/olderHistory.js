// Lays messages read further back under the ones the screen holds. Pure.
import { earlierPos } from './messagePos.js'

// What makes two bubbles the same message: the record's uuid within a role (and kind, for the system cards), or the
// question it asks when the record gives the bubble none.
function identity(message) {
  if (message.uuid) return `${message.role}:${message.kind || ''}:${message.uuid}`
  const question = message.askUserQuestion?.tool_use_id
  return question ? `question:${question}` : null
}

// One reply can reach the screen in two reads, each with part of its rows.
function joined(held, older) {
  const heldTools = held.tools || []
  const known = new Set(heldTools.map(tool => tool.id))
  const olderTools = (older.tools || []).filter(tool => !known.has(tool.id))
  return {
    ...held,
    ...(held.role === 'agent' ? {
      text: held.text || older.text,
      thinking: held.thinking || older.thinking,
      tools: [...olderTools, ...heldTools],
    } : {}),
    pos: earlierPos(held.pos, older.pos),
  }
}

/**
 * `{ messages, added }`: `held` with `older` in front of it, a message both have kept once (in the place `held` has
 * it), and the messages that were not held.
 */
export function mergeOlder(held, older) {
  const places = new Map()
  held.forEach((message, index) => { const key = identity(message); if (key) places.set(key, index) })
  const kept = [...held]
  const added = []
  for (const message of older) {
    const at = places.get(identity(message))
    if (at === undefined) added.push(message)
    else kept[at] = joined(kept[at], message)
  }
  return { messages: [...added, ...kept], added }
}
