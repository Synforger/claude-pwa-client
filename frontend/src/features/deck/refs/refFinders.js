// What in a sentence looks like a reference: a pull request number, a commit hash, a file path, a web address, a span in
// backticks, and a row of a book (`personal#325`). Each finder returns the places it found as `{ start, end, ... }` and
// decides nothing about repositories (`refReader.js` does). No screen, no request. Used by `refReader.js`.

// The marks a name of a path cannot hold: a blank, a quote, a bracket, a colon (a `:12` line number ends the path), a
// sentence mark, and the full-width marks a Japanese sentence closes with.
const NAME_STOPS = String.raw`\s\x60"'()\[\]{}<>:*?|\\/,;=、。・…）」』】！？`
const SEGMENT = String.raw`[^${NAME_STOPS}]+`
const LAST_NAME = String.raw`[^${NAME_STOPS}]*[^${NAME_STOPS}.]`
// The extension ends at a letter or digit that is not one, so `x.mdを見て` is the file `x.md` and `1/2.5` is no file.
const EXTENSION = String.raw`\.[A-Za-z][A-Za-z0-9]{0,7}(?![A-Za-z0-9_])`
// What comes before a path or an address that begins here: not a part of a longer one (`https://a/b.md`, `a.b/c`).
const NOT_INSIDE = String.raw`(?<![\w/.:~@%=#&?-])`

const PATH_RE = new RegExp(String.raw`${NOT_INSIDE}(?:~\/|\/|(?:\.{1,2}\/)+)?(?:${SEGMENT}\/)+(?:${SEGMENT}?${EXTENSION}|${LAST_NAME})?`, 'gu')
const URL_RE = /https?:\/\/[^\s`"'<>）」』】、。]+/gu
const BACKTICK_RE = /`([^`\n]+)`/gu
const PULL_RE = /(?<![\w/.#-])(PR\s?)?#(\d+)(?![\w-])/gu
const OWNER_PULL_RE = /(?<![\w/.-])([A-Za-z0-9][A-Za-z0-9_.-]*\/[A-Za-z0-9_.-]+)#(\d+)(?![\w-])/gu
const ROW_RE = /(?<![\w#/.-])([a-z][a-z0-9_-]*)#(\d+)(?![\w-])/gu
const HASH_RE = /(?<![\w/.#-])[0-9a-f]{7,40}(?![\w-])/gu
const ENDS_WITH_EXTENSION = new RegExp(`${EXTENSION}$`)

/** Every match of a global pattern as `{ start, end, match }`. */
function matchesOf(pattern, text) {
  return [...text.matchAll(pattern)].map((match) => ({ start: match.index, end: match.index + match[0].length, match }))
}

/** A hash is hexadecimal with at least one digit and one letter: `added`, `deadbeef` and `20261221` are no commit. */
const looksLikeHash = (text) => /\d/.test(text) && /[a-f]/.test(text)

/** Whether a word written like a path is one: `~/…`, a path from the root with 3 names (or a file), or a folder / file with a `/`. */
export function looksLikePath(text) {
  if (text.startsWith('~/')) return true
  const names = text.replace(/^(?:\.{0,2}\/)+/, '').split('/').filter(Boolean)
  if (text.startsWith('/')) return names.length >= 3 || (names.length >= 2 && ENDS_WITH_EXTENSION.test(text))
  if (/^\.{1,2}\//.test(text)) return ENDS_WITH_EXTENSION.test(text) || text.endsWith('/')
  if (text.endsWith('/')) return names.length >= 2
  return names.length >= 2 && ENDS_WITH_EXTENSION.test(text)
}

export const findPaths = (text) => matchesOf(PATH_RE, text).filter(({ match }) => looksLikePath(match[0])).map(({ start, end, match }) => ({ start, end, path: match[0] }))
export const findUrls = (text) => matchesOf(URL_RE, text).map(({ start, end, match }) => ({ start, end, url: match[0].replace(/[.,;]+$/, '') }))
export const findBackticks = (text) => matchesOf(BACKTICK_RE, text).map(({ start, end, match }) => ({ start, end, inner: match[1] }))
export const findOwnerPulls = (text) => matchesOf(OWNER_PULL_RE, text).map(({ start, end, match }) => ({ start, end, slug: match[1], number: Number(match[2]) }))
export const findRows = (text) => matchesOf(ROW_RE, text).map(({ start, end, match }) => ({ start, end, name: match[1], id: Number(match[2]) }))
export const findPulls = (text) => matchesOf(PULL_RE, text).map(({ start, end, match }) => ({ start, end, number: Number(match[2]) }))
export const findHashes = (text) => matchesOf(HASH_RE, text).filter(({ match }) => looksLikeHash(match[0])).map(({ start, end, match }) => ({ start, end, hash: match[0] }))

/** What a whole backtick span is: a hash, a `#123`, a row of a book or a path as it stands; `null` when it is a command to copy. */
export function wholeRef(inner) {
  const text = inner.trim()
  if (/^[0-9a-f]{7,40}$/.test(text) && looksLikeHash(text)) return { kind: 'commit', hash: text }
  const pull = /^(?:PR\s?)?#(\d+)$/.exec(text)
  if (pull) return { kind: 'pr', number: Number(pull[1]) }
  const row = /^([a-z][a-z0-9_-]*)#(\d+)$/.exec(text)
  if (row) return { kind: 'row', book: row[1], id: Number(row[2]) }
  const path = findPaths(text)[0]
  if (path && path.start === 0 && path.end === text.length) return { kind: 'path', path: text }
  return null
}
