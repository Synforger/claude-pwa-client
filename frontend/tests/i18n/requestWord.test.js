import { describe, it, expect } from 'vitest'
import ja from '../../src/i18n/ja.json'
import en from '../../src/i18n/en.json'

// The screens call the fourth level of a row a request (依頼); `subtask` and `sub` are the names of the command's arguments and of the database, not of the screen.
describe('the word the screens use for the level under a task', () => {
  it('names the request in the counts of both languages', () => {
    for (const key of ['deck.list_subs_count', 'deck.kanban_subs']) {
      expect(ja[key], key).toContain('依頼')
      expect(en[key], key).toMatch(/request/i)
    }
  })

  it('is right for one request as for many: a count is not put before a plural noun (there is no plural form in a sentence)', () => {
    for (const key of ['deck.list_subs_count', 'deck.kanban_subs']) {
      for (const count of [0, 1, 2]) {
        const text = en[key].replace('{count}', String(count))
        expect(text, `${key} for ${count}`).not.toMatch(/\d requests\b/i)
      }
    }
  })

  it('leaves "sub", "subtask" and "サブ" out of every sentence of Deck', () => {
    const found = []
    for (const [lang, dict] of [['ja', ja], ['en', en]]) {
      for (const [key, value] of Object.entries(dict)) {
        if (key.startsWith('deck.') && /\bsub(task)?s?\b|サブ/i.test(String(value))) found.push(`${lang} ${key}: ${value}`)
      }
    }
    expect(found).toEqual([])
  })
})
