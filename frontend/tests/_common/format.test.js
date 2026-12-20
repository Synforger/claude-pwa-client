// A tool the registry does not know is a row headed by its name and its first text, with no picture before it.
import { describe, it, expect } from 'vitest'
import { formatTool } from '../../src/_common/format.js'
import { SHORT_LABEL_MAX } from '../../src/tools/_shared.js'

describe('the row of a tool that is not in the registry', () => {
  it('is headed by its name and its first text, with no picture', () => {
    expect(formatTool({ id: '1', name: 'mcp__srv__lookup', input: { q: 'cats' } }).shortLabel).toBe('srv.lookup cats')
  })

  it('is headed by its name alone when it has no text', () => {
    expect(formatTool({ id: '1', name: 'Mystery', input: { n: 3 } }).shortLabel).toBe('Mystery')
  })

  it('keeps the head within the length of a row', () => {
    const shortLabel = formatTool({ id: '1', name: 'Mystery', input: { q: 'a'.repeat(200) } }).shortLabel
    expect(shortLabel.startsWith('Mystery a')).toBe(true)
    expect(shortLabel.length).toBeLessThanOrEqual(SHORT_LABEL_MAX + 1)
  })
})
