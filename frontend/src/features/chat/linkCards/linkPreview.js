// What the page behind a link says of itself (its title and picture), asked of the backend once for each address and
// kept in memory while the screen lives. Used by LinkCard.jsx.
import { apiFetch } from '../../../_common/api.js'

// The backend reads a few pages at a time, each within a few seconds, so an answer can wait for its turn.
const ANSWER_TIMEOUT_MS = 30_000
const NOTHING = Object.freeze({ title: null, image: null })

const answers = new Map() // url → { title, image }
const asked = new Map() // url → Promise of the answer

async function ask(url) {
  try {
    const response = await apiFetch('/link-preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
      timeoutMs: ANSWER_TIMEOUT_MS,
    })
    if (!response.ok) return NOTHING
    const { title, image } = await response.json()
    return { title: title || null, image: image || null }
  } catch {
    // the card stays as its link wrote it
    return NOTHING
  }
}

/** The answer kept for `url`; undefined before there is one. */
export function knownPreview(url) {
  return answers.get(url)
}

/** The answer for `url`: `{ title, image }`, both null when there is nothing to add. One address is asked once. */
export function loadPreview(url) {
  let answer = asked.get(url)
  if (!answer) {
    answer = ask(url).then((preview) => {
      answers.set(url, preview)
      return preview
    })
    asked.set(url, answer)
  }
  return answer.then(() => answers.get(url))
}

/** Drop the picture of `url` that could not be loaded, so that no card shows its frame again. Returns the answer. */
export function removePreviewImage(url) {
  const preview = { ...(answers.get(url) || NOTHING), image: null }
  answers.set(url, preview)
  return preview
}
