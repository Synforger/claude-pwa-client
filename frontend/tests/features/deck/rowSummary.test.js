// What a row of "your turn" says it asks and why, in sentences made from the row alone: who asks, from where in the work, the conclusion, the recommendation,
// the candidates, the days, why and the words it was asked in; a part the row has no value for leaves its sentence out, and the sentence that says what it asks is always there.
import { describe, it, expect, beforeEach, afterEach } from 'vitest'
import { resetAgentNames, takeAgentNames } from '../../../src/features/deck/agentNames.js'
import ja from '../../../src/i18n/ja.json'
import en from '../../../src/i18n/en.json'
import { summaryLines } from '../../../src/features/deck/rowSummary.js'
import { rowOf } from '../../../src/features/deck/yourTurnRow.js'
import { AGENT_NAMES } from './sampleBoard.js'
import { OPEN_TALK, QUESTION, TASK_QUESTION } from './sampleYourTurn.js'

// the names the agents' ids are written as (the table the backend gives with every picture)
beforeEach(() => takeAgentNames({ agents: AGENT_NAMES }))
afterEach(() => resetAgentNames())

const tOf = (words) => (key, params = {}) => String(words[key] ?? key).replace(/\{(\w+)\}/g, (_, name) => String(params[name] ?? ''))
const tJa = tOf(ja)
const tEn = tOf(en)
const TODAY = '2026-12-13'
const asked = { ...QUESTION, item: { ...QUESTION.item, owner: 'agent_a:tiers/AP/tiers/Deck', request_text: 'Decide where the books live' } }

describe('the sentences of a row', () => {
  it('says who asks what from where, then the conclusion, what is offered, why and the words it was asked in, in that order', () => {
    const lines = summaryLines(rowOf(asked, TODAY), tJa)
    expect(lines.map((line) => line.name)).toEqual(['ask', 'conclusion', 'offer', 'why', 'request'])
    expect(lines[0].text).toBe('AP / Deckが、Ship Deck › Deck core › Tables and rules の中で『Where do the books live?』を訊いています。')
    expect(lines[1].text).toBe('いまの結論: One file for each boundary')
    expect(lines[2].text).toBe('推奨は『Under the boundary』。 候補は Under the boundary / In the state folder。 期限は 12/13 ⚑ 12/15。')
    expect(lines[3].text).toBe('訊く理由: The books must live where the guard can read them')
    expect(lines[4].text).toBe('頼まれた言葉: Decide where the books live')
  })

  it('says it in English with the same parts', () => {
    expect(summaryLines(rowOf(asked, TODAY), tEn)[0].text).toBe("AP / Deck asks 'Where do the books live?' within Ship Deck › Deck core › Tables and rules.")
  })

  it('names no one for a row with no tier and nothing of the way for a row with none', () => {
    const lonely = rowOf({ item: { ...OPEN_TALK.item, owner: null }, path: [] }, TODAY)
    expect(summaryLines(lonely, tEn)).toEqual([
      { name: 'ask', text: "Asks 'How should the week look on a phone?'." },
      { name: 'offer', text: 'Due: 12/9.' },
    ])
  })

  it('leaves out the sentences of what the row does not have', () => {
    const bare = rowOf({ item: { ...OPEN_TALK.item, due: null, owner: 'agent_a:normal' }, path: OPEN_TALK.path }, TODAY)
    const lines = summaryLines(bare, tEn)
    expect(lines.map((line) => line.name)).toEqual(['ask'])
    expect(lines[0].text).toBe("Alpha asks 'How should the week look on a phone?' within Ship Deck › Deck core › Tables and rules.")
  })
})

describe('the sentences of a task that asks', () => {
  it('names the question, the task and the way, in both languages, and the days are the question\'s', () => {
    const row = rowOf(TASK_QUESTION, TODAY)
    expect(summaryLines(row, tEn)[0].text).toBe("AP / Deck asks 'Which seat to buy?' on the task 'Build the seat' within Ship Deck › Deck core.")
    expect(summaryLines(row, tJa)[0].text).toBe('AP / Deckが、Ship Deck › Deck core の中のタスク『Build the seat』で『Which seat to buy?』を訊いています。')
    expect(summaryLines(row, tEn).map((line) => line.name)).toEqual(['ask', 'conclusion', 'offer'])
    expect(summaryLines(row, tEn)[2].text).toContain('Due: 12/14')
  })

  it('drops the tier and the way when the row has none', () => {
    const row = rowOf({ item: { ...TASK_QUESTION.item, assignee: null }, path: [] }, TODAY)
    expect(summaryLines(row, tEn)[0].text).toBe("Asks 'Which seat to buy?' on the task 'Build the seat'.")
  })
})
