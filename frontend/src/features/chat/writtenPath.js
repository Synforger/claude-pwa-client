// A path written in a reply without its start (= `tiers/AP/plans/x.md`, `./x.md`): how to spot one in a sentence, and how to
// find the file it names. The agent writes it from where it works (its tier's folder, its root, the root of its repository), so
// the backend looks for it upward from the tab's tier folder (`GET /file/resolve`). Words that no folder holds are no path:
// it stays the text it was written as.
import { createContext } from 'react'
import { apiFetch } from '../../_common/api.js'

// The marks a name of a path cannot hold: a blank, a quote, a bracket, a colon (= a `:12` line number ends the path) or a
// sentence mark.
const NAME_STOPS = String.raw`\s\x60"'()\[\]<>:*?|\\/,;、。`
const SEGMENT = String.raw`[^${NAME_STOPS}]+`
// The last name when it has no extension (= a folder, a branch): it does not end with a dot, so a full stop that closes the
// sentence is not read into it.
const LAST_NAME = String.raw`[^${NAME_STOPS}]*[^${NAME_STOPS}.]`
// From `./` or `../` or a folder, up to the last name: a file with an extension, tried first (its extension ends at a letter or
// digit that is not one, so a Japanese word written on without a blank, `x.mdを見て`, is not read into the file's name), else
// a name without one, else the closing `/`. Whether the path is there is the backend's to say (`and/or` is no path).
const RELATIVE_BODY = String.raw`(?:\.{1,2}\/)*(?:${SEGMENT}\/)+(?:${SEGMENT}?\.[A-Za-z0-9]{1,8}(?![A-Za-z0-9_])|${LAST_NAME})?`
// What comes before a path that begins here: not a part of a longer path or address (`~/a/b.md`, `https://a/b.md`).
export const RELATIVE_PATH_SOURCE = String.raw`(?<![\w/.:~@%=#&?-])(?!~\/)${RELATIVE_BODY}`
export const RELATIVE_PATH_WHOLE = new RegExp(String.raw`^${RELATIVE_BODY}$`)

// A path that is nowhere stays asked about for this long (= the agent may write the file a moment after naming it).
const MISSING_KEEP_MS = 30_000
const asked = new Map()

async function askBackend(sessionId, written) {
  try {
    const response = await apiFetch(
      `/file/resolve?path=${encodeURIComponent(written)}&session_id=${encodeURIComponent(sessionId)}`,
      { retry: 0 },
    )
    if (!response.ok) return null
    return (await response.json()).path ?? null
  } catch {
    return null
  }
}

// The full path of `written` for the tab `sessionId` (null when no folder holds it). One question per path: the answer is kept.
export function resolveWrittenPath(sessionId, written, now = Date.now()) {
  const key = `${sessionId}\n${written}`
  const kept = asked.get(key)
  if (kept && (kept.path || now - kept.at < MISSING_KEEP_MS)) return kept.promise
  const entry = { at: now, path: null, promise: null }
  entry.promise = askBackend(sessionId, written).then((path) => {
    entry.path = path
    return path
  })
  asked.set(key, entry)
  return entry.promise
}

export function forgetWrittenPaths() {
  asked.clear()
}

// The tab whose reply is drawn (= the folder a relative path starts from). Null where no tab writes (= the memo).
export const ReplyTabContext = createContext(null)
