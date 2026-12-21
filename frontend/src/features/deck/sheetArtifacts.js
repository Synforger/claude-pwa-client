// What a row's work made, found in the sentences the row and its work done say: each pull request, commit, web address, file path and command once, in the order they are first written. A number whose
// repository the sentence does not say is not a deliverable here (it stays text, as in `refs/refReader.js`). No screen, no request. Used by `SheetArtifacts.jsx`.

import { readRefs } from './refs/refReader.js'

const ARTIFACT_KINDS = new Set(['pr', 'commit', 'url', 'path', 'command'])
const LOG_WORDS = ['what', 'decided', 'next', 'body']

/** The sentences of a row that may name what the work made: its proof of done, its deliverable, its next step and its answer, and each part of each entry of its work done (`log`, `notes`). */
export function sentencesOf(item, record) {
  const written = [...record.log, ...record.notes].flatMap((entry) => LOG_WORDS.map((word) => entry[word]))
  return [item.done_evidence, item.deliverable, item.next_step, item.answer, ...written].filter((text) => typeof text === 'string' && text !== '')
}

/** The words a deliverable is drawn as: a pull request with its repository (`claude-pwa-client #735`), a commit as its short hash, the rest as written. */
export function labelOf(part) {
  if (part.kind === 'pr' && part.slug) return `${part.slug.split('/').at(-1)} #${part.number}`
  return part.text
}

const keyOf = (part) => `${part.kind}:${part.url ?? part.path ?? part.text}`

/** @returns {ReturnType<typeof readRefs>} each deliverable the sentences name, once */
export function artifactsOf(sentences) {
  const found = new Map()
  for (const part of sentences.flatMap((sentence) => readRefs(sentence))) {
    if (ARTIFACT_KINDS.has(part.kind) && !found.has(keyOf(part))) found.set(keyOf(part), part)
  }
  return [...found.values()]
}
