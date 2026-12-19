// The sentence "Talk ›" writes in the input field of the conversation it sends the operator to, for each of the four doors: a proposal (its sentence, the
// heading of the card for an old bundle that has none), a change (the first row it holds and what was done to it), an answered row (its title) and a
// question (its title).
import { describe, it, expect } from 'vitest'
import ja from '../../../src/i18n/ja.json'
import en from '../../../src/i18n/en.json'
import { answeredPrefill, changedPrefill, proposalPrefill, questionPrefill, whatChanged } from '../../../src/features/deck/talkPrefill.js'

const tOf = (words) => (key, params = {}) => String(words[key] ?? key).replace(/\{(\w+)\}/g, (_, name) => String(params[name] ?? ''))
const tJa = tOf(ja)
const tEn = tOf(en)

const entry = (fields) => ({ item: { title: '週の画面' }, added: false, diffs: [], cancel: null, order: null, ...fields })

describe('what is written for the conversation of a proposal', () => {
  it('says the sentence of the bundle, and the heading of the card for an old bundle with none', () => {
    expect(proposalPrefill({ summary: '提案の画面を直す' }, '見出し', tJa)).toBe('提案『提案の画面を直す』について: ')
    expect(proposalPrefill({ summary: '' }, '足す 1', tJa)).toBe('提案『足す 1』について: ')
    expect(proposalPrefill({ summary: 'Fix the screen' }, 'x', tEn)).toBe("About the proposal 'Fix the screen': ")
  })
})

describe('what is written for the conversation of a change', () => {
  it('names the first row of the card and what was done to it', () => {
    const title = entry({ diffs: [{ field: 'title', from: '週', to: '週と月' }] })
    expect(changedPrefill({ entries: [title] }, tJa)).toBe('変更『週の画面: 題 週 → 週と月』について: ')
    expect(changedPrefill({ entries: [entry({ added: true })] }, tJa)).toBe('変更『週の画面: 作った行』について: ')
    expect(changedPrefill({ entries: [entry({ cancel: 'no need' })] }, tJa)).toBe('変更『週の画面: 取りやめ』について: ')
    expect(changedPrefill({ entries: [entry({})] }, tJa)).toBe('変更『週の画面』について: ')
    expect(changedPrefill({ entries: [] }, tJa)).toBe('')
  })

  it('says a field with no value as none, and a move as the places', () => {
    expect(whatChanged(entry({ diffs: [{ field: 'title', from: null, to: 'x' }] }), tJa)).toBe('題 なし → x')
    expect(whatChanged(entry({ order: { from: 0, to: 2 } }), tJa)).toBe('順を 1 番目から 3 番目へ')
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
