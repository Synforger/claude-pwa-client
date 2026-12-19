// @vitest-environment jsdom
//
// The band at the top of the conversation of a question: which question the talk is about and what the question says, drawn from the first moment the screen is
// in the tab the operator was sent to about it (or in a fork Deck made before it stopped making them; the row comes from the book, once for each row), forgotten
// when the screen leaves the tab, and nothing for any other conversation.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import QuestionBand from '../../../src/features/deck/QuestionBand.jsx'
import { briefOf, parseRowMark } from '../../../src/features/deck/questionBrief.js'
import { clearQuestionTalk, getSnapshot as getQuestionTalk, setQuestionTalk } from '../../../src/features/deck/questionTalk.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'

const ROW = { id: 7, book: 'personal', title: 'How many colours?', conclusion: 'Five or seven', recommendation: 'Seven', candidates: ['Five', 'Seven'], due: '2026-12-15', deadline: null }
const TABS = [
  { id: 'tab-a', title: 'a', created_at: 1 },
  { id: 'tab-b', title: 'b', created_at: 1 },
  { id: 'tab-fork', title: 'task › question', created_at: 2, parent_id: 'tab-a', deck_fork: 'personal:7' },
  { id: 'tab-fork-unread', title: 'task › other', created_at: 3, parent_id: 'tab-a', deck_fork: 'personal:8' },
]

beforeEach(() => {
  api.fetchItems.mockResolvedValue({ books: [{ name: 'personal', items: [ROW] }] })
  setSessions(TABS)
  setActiveId('tab-a')
})

afterEach(() => {
  cleanup()
  act(() => clearQuestionTalk())
  act(() => setSessions([]))
  vi.resetAllMocks()
})

describe('the band of a question\'s conversation', () => {
  it('names the question and says its conclusion, recommendation, candidates and due, as soon as the screen is in the fork', async () => {
    const { queryByTestId, findByTestId } = render(<QuestionBand />)
    expect(queryByTestId('deck-question-band')).toBeNull()
    act(() => setActiveId('tab-fork'))
    expect((await findByTestId('deck-question-band-title')).textContent).toBe("Talking about the question 'How many colours?'")
    expect(queryByTestId('deck-question-band-conclusion').textContent).toBe('Conclusion: Five or seven')
    expect(queryByTestId('deck-question-band-recommendation').textContent).toBe('Recommendation: Seven')
    expect(queryByTestId('deck-question-band-candidates').textContent).toBe('Candidates: Five / Seven')
    expect(queryByTestId('deck-question-band-due').textContent).toBe('Due: due 2026-12-15')
    expect(api.fetchItems).toHaveBeenCalledTimes(1)
  })

  it('goes with the fork, and a conversation that is no fork of Deck has none', async () => {
    const { queryByTestId, findByTestId } = render(<QuestionBand />)
    act(() => setActiveId('tab-fork'))
    await findByTestId('deck-question-band')
    act(() => setActiveId('tab-a'))
    await waitFor(() => expect(queryByTestId('deck-question-band')).toBeNull())
  })

  it('is drawn for the tab the operator was sent to about the question, and forgets the question when the screen leaves that tab', async () => {
    const { queryByTestId, findByTestId } = render(<QuestionBand />)
    act(() => { setActiveId('tab-b'); setQuestionTalk('tab-b', 'personal', 7) })
    expect((await findByTestId('deck-question-band-title')).textContent).toBe("Talking about the question 'How many colours?'")
    act(() => setActiveId('tab-a'))
    await waitFor(() => expect(queryByTestId('deck-question-band')).toBeNull())
    expect(getQuestionTalk()).toBeNull()
    act(() => setActiveId('tab-b'))
    expect(queryByTestId('deck-question-band')).toBeNull()
  })

  it('draws nothing for a tab other than the one the operator was sent to', async () => {
    const { queryByTestId } = render(<QuestionBand />)
    act(() => { setActiveId('tab-b'); setQuestionTalk('tab-b', 'personal', 7) })
    act(() => setActiveId('tab-a'))
    expect(queryByTestId('deck-question-band')).toBeNull()
  })

  it('draws nothing when the row cannot be read', async () => {
    api.fetchItems.mockRejectedValue(new Error('offline'))
    const { queryByTestId } = render(<QuestionBand />)
    act(() => setActiveId('tab-fork-unread'))
    await waitFor(() => expect(api.fetchItems).toHaveBeenCalled())
    expect(queryByTestId('deck-question-band')).toBeNull()
  })
})

describe('the mark of a fork and the lines of its row', () => {
  it('reads the book and the row of a mark, and none from anything else', () => {
    expect(parseRowMark('personal:7')).toEqual({ book: 'personal', id: 7 })
    expect(parseRowMark('a:b:12')).toEqual({ book: 'a:b', id: 12 })
    expect(parseRowMark('personal:proposal-3')).toBeNull()
    expect(parseRowMark(null)).toBeNull()
  })

  it('leaves out the lines a row has no value for', () => {
    expect(briefOf({ title: ' Q ', candidates: [], due: null })).toEqual({ title: 'Q', question: '', conclusion: '', recommendation: '', candidates: '', due: '' })
    expect(briefOf({ title: 'Q', deadline: '2026-12-20', candidates: ['a', ' ', 'b'] })).toMatchObject({ candidates: 'a / b', due: '⚑ 2026-12-20' })
  })

  it('names the question a task asks apart from the task, and takes the question\'s own day', () => {
    const asking = { level: 'task', title: 'Build it', wait_condition: ' Which one? ', due: '2026-12-20', question_due: '2026-12-22', candidates: [] }
    expect(briefOf(asking)).toMatchObject({ title: 'Build it', question: 'Which one?', due: 'due 2026-12-22' })
    expect(briefOf({ ...asking, level: 'subtask' }).question).toBe('')
  })
})
