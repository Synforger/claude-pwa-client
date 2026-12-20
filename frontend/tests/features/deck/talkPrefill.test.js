// The sentence "Talk ›" writes in the input field of the conversation it sends the operator to, for each of the three doors: a proposal (its sentence, the
// heading of the card for an old bundle that has none), an answered row (its title) and a question (its title).
import { describe, it, expect } from 'vitest'
import ja from '../../../src/i18n/ja.json'
import en from '../../../src/i18n/en.json'
import { answeredPrefill, proposalPrefill, questionPrefill } from '../../../src/features/deck/talkPrefill.js'

const tOf = (words) => (key, params = {}) => String(words[key] ?? key).replace(/\{(\w+)\}/g, (_, name) => String(params[name] ?? ''))
const tJa = tOf(ja)
const tEn = tOf(en)

describe('what is written for the conversation of a proposal', () => {
  it('says the sentence of the bundle, and the heading of the card for an old bundle with none', () => {
    expect(proposalPrefill({ summary: '提案の画面を直す' }, '見出し', tJa)).toBe('提案『提案の画面を直す』について: ')
    expect(proposalPrefill({ summary: '' }, '足す 1', tJa)).toBe('提案『足す 1』について: ')
    expect(proposalPrefill({ summary: 'Fix the screen' }, 'x', tEn)).toBe("About the proposal 'Fix the screen': ")
  })
})

describe('what is written for the conversation of an answered row', () => {
  it('names the question', () => {
    expect(answeredPrefill({ title: '幅は何本にするか' }, tJa)).toBe('『幅は何本にするか』の答えについて: ')
    expect(answeredPrefill({ title: 'How many?' }, tEn)).toBe("About the answer to 'How many?': ")
  })
})

describe('what is written for the conversation of a question', () => {
  it('names the question by its title', () => {
    expect(questionPrefill({ title: '色はいくつ' }, tJa)).toBe('問い『色はいくつ』について: ')
    expect(questionPrefill({ title: 'How many colours?' }, tEn)).toBe("About the question 'How many colours?': ")
  })
})
