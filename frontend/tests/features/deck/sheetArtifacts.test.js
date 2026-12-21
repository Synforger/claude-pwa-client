import { describe, it, expect } from 'vitest'
import { artifactsOf, labelOf, sentencesOf } from '../../../src/features/deck/sheetArtifacts.js'

describe('the sentences that may name what the work made', () => {
  it('are the proof, the deliverable, the next step, the answer and each part of the work done, and none of the empty ones', () => {
    const item = { done_evidence: 'p', deliverable: null, next_step: 'n', answer: '' }
    const record = { log: [{ what: 'w', decided: null, next: 'x', body: null }], notes: [{ what: null, decided: 'd', next: null, body: 'b' }] }
    expect(sentencesOf(item, record)).toEqual(['p', 'n', 'w', 'x', 'd', 'b'])
  })
})

describe('what the work made', () => {
  it('is each pull request, commit, address, path and command once, in the order first written, and a number with no repository is none', () => {
    const found = artifactsOf(['client #7 (abc1234) and `task check`', 'client #7 again, scripts/x.py and https://example.test/a, PR #9', '`task check`'])
    expect(found.map((part) => [part.kind, labelOf(part)])).toEqual([['pr', 'claude-pwa-client #7'], ['commit', 'abc1234'], ['command', 'task check'], ['path', 'scripts/x.py'], ['url', 'https://example.test/a']])
  })

  it('is none for sentences that name nothing', () => {
    expect(artifactsOf(['plain words', 'a row personal#3'])).toEqual([])
  })
})
