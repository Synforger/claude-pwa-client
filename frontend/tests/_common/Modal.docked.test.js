// The windows that stop above the input field (the notes, a file opened from the chat) while the tab list is kept on the left of a wide screen. The input field starts beside
// the list, so a window laid over the list as well leaves an empty corner under it. How it looks is tried in a headless Chrome; here is what the stylesheets promise, for every such window.
import { readdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC_DIR = resolve(import.meta.dirname, '../../src')

/** The rules of a stylesheet as `{ selector, body }`. */
const rulesOf = (text) => [...text.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(([, selector, body]) => ({ selector: selector.trim(), body }))
const rules = readdirSync(SRC_DIR, { recursive: true }).filter((name) => name.endsWith('.css')).flatMap((name) => rulesOf(readFileSync(resolve(SRC_DIR, name), 'utf-8')))
const aboveInput = rules.filter((rule) => /(^|[\s;])bottom:\s*var\(--chat-input-h/.test(rule.body)).map((rule) => rule.selector)

describe('the windows that stop above the input field', () => {
  it('finds the class they share', () => {
    expect(aboveInput).toEqual(['.modal-overlay-preview'])
  })

  it.each(aboveInput)('%s starts where the docked tab list ends', (selector) => {
    const docked = rules.find((rule) => rule.selector === `.app.drawer-docked ${selector}`)
    expect(docked?.body).toMatch(/left:\s*var\(--docked-drawer-w\)/)
  })

  it.each(['features/notes/NoteModal.jsx', 'features/file-preview/FilePreviewModal.jsx'])('%s uses the class', (name) => {
    expect(readFileSync(resolve(SRC_DIR, name), 'utf-8')).toContain('className="modal-overlay modal-overlay-preview"')
  })
})
