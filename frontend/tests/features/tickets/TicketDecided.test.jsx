// @vitest-environment jsdom
//
// 票の画面の決めの枠: 頭の「今」 の下に 3 行で出し、 候補と経緯は畳み、 「戻して」 は同じ枠の中で開いて送り、 送ると「戻すよう伝えました」 になる。
// 覆した決めは畳んだ「前の決め」 に入る。
import { it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, waitFor, act, within } from '@testing-library/react'
import TicketView from '../../../src/features/tickets/TicketView.jsx'
import { setOverlay } from '../../../src/state/ui.js'
import { applyTicketsSnapshot } from '../../../src/state/tickets.js'
import * as sessions from '../../../src/state/sessions.js'

const ID = 'home-261207-01'
const DECIDED_AT = '2026-12-07T09:30:00.000+00:00'
const line = (kind, at, extra = {}) => ({ kind, at, tab: '', tab_title: '', tier: '', text: '', ...extra })
const decision = (at, what, extra = {}) => line('added', at, {
  tab: 'ses_a', tab_title: 'client work', decided: true, text: `${what}\nWhy ${what}\nRevert ${what}\n\nCandidates for ${what}`, ...extra,
})
const detail = (extra = {}, entries = []) => ({
  ok: true, id: ID, status: 'open', wants: null, holder: 'ses_a', opener: 'ses_a', place_outside: true,
  answer_pending: [], last_delivery: null, attention: null,
  head: { now: 'Keep the old door', ask: null, tally: null },
  entries: [line('opened', '2026-12-07T09:00:00.000+00:00', { tab: 'ses_a', tab_title: 'client work', title: 'Doors', text: 'Fix the door' }), ...entries],
  ...extra,
})

let calls
function serve(responses) {
  calls = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init = {}) => {
    const path = String(url).replace(/^https?:\/\/[^/]+/, '')
    calls.push({ path, method: init.method || 'GET', body: init.body ? JSON.parse(init.body) : null })
    const answer = responses(path, init.method || 'GET', calls.length)
    return new Response(JSON.stringify(answer.body), { status: answer.status ?? 200 })
  })
}
const posts = () => calls.filter((call) => call.method === 'POST')

beforeEach(() => {
  vi.spyOn(sessions, 'getSnapshot').mockReturnValue({ activeId: 'ses_a', sessions: [{ id: 'ses_a', title: 'client work' }] })
  act(() => { setOverlay('ticket', ID) })
})

afterEach(() => {
  act(() => { setOverlay('ticket', null); applyTicketsSnapshot({ tickets: [], peers: {} }) })
  cleanup()
  vi.restoreAllMocks()
})

it('shows a decision under the head as three labelled lines and the button, with the candidates folded', async () => {
  serve(() => ({ body: detail({}, [decision(DECIDED_AT, 'Keep the old door')]) }))
  render(<TicketView />)
  const frame = await screen.findByTestId('ticket-decided')
  expect(within(frame).getByTestId('ticket-decided-what').textContent).toContain('Keep the old door')
  expect(within(frame).getByTestId('ticket-decided-why').textContent).toContain('Why Keep the old door')
  expect(within(frame).getByTestId('ticket-decided-undo').textContent).toContain('Revert Keep the old door')
  expect(within(frame).getByTestId('ticket-overturn')).toBeTruthy()
  expect(within(frame).queryByTestId('ticket-decided-rest')).toBeNull()
  expect(screen.getByTestId('ticket-head').contains(frame)).toBe(true)
})

it('opens the candidates and how it came about when the fold is pressed, and closes them again', async () => {
  serve(() => ({ body: detail({}, [decision(DECIDED_AT, 'Keep the old door')]) }))
  render(<TicketView />)
  const more = await screen.findByTestId('ticket-decided-more')
  fireEvent.click(more)
  expect(screen.getByTestId('ticket-decided-rest').textContent).toBe('Candidates for Keep the old door')
  fireEvent.click(screen.getByTestId('ticket-decided-more'))
  expect(screen.queryByTestId('ticket-decided-rest')).toBeNull()
})

it('has no fold when the decision has nothing after its three lines', async () => {
  serve(() => ({ body: detail({}, [decision(DECIDED_AT, 'Keep', { text: 'a\nb\nc' })]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  expect(screen.queryByTestId('ticket-decided-more')).toBeNull()
})

it('shows the newest decision first', async () => {
  serve(() => ({ body: detail({}, [decision('2026-12-07T09:10:00.000+00:00', 'Old'), decision('2026-12-07T09:40:00.000+00:00', 'New')]) }))
  render(<TicketView />)
  await screen.findAllByTestId('ticket-decided')
  expect(screen.getAllByTestId('ticket-decided').map((frame) => frame.dataset.at)).toEqual([
    '2026-12-07T09:40:00.000+00:00', '2026-12-07T09:10:00.000+00:00'])
})

it('shows no frame when the ticket has no decision', async () => {
  serve(() => ({ body: detail({}, [line('added', '2026-12-07T09:10:00.000+00:00', { tab: 'ses_a', tab_title: 'client work', text: 'did it' })]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-head')
  expect(screen.queryByTestId('ticket-decided')).toBeNull()
  expect(screen.queryByTestId('ticket-decided-past')).toBeNull()
})

it('still draws the decision among the lines by time, as plain text', async () => {
  serve(() => ({ body: detail({}, [decision(DECIDED_AT, 'Keep <b>it</b>')]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  const [added] = screen.getAllByTestId('ticket-entry')
  expect(added.dataset.kind).toBe('added')
  expect(added.textContent).toContain('Keep <b>it</b>')
})

it('opens a word field and the two buttons in the same frame, without the browser\'s confirm window', async () => {
  const confirm = vi.spyOn(window, 'confirm')
  serve(() => ({ body: detail({}, [decision(DECIDED_AT, 'Keep the old door')]) }))
  render(<TicketView />)
  fireEvent.click(await screen.findByTestId('ticket-overturn'))
  const frame = screen.getByTestId('ticket-decided')
  expect(within(frame).getByTestId('ticket-overturn-field')).toBeTruthy()
  expect(within(frame).getByTestId('ticket-overturn-send')).toBeTruthy()
  expect(within(frame).queryByTestId('ticket-overturn')).toBeNull()
  fireEvent.click(within(frame).getByTestId('ticket-overturn-cancel'))
  expect(screen.queryByTestId('ticket-overturn-box')).toBeNull()
  expect(screen.getByTestId('ticket-overturn')).toBeTruthy()
  expect(confirm).not.toHaveBeenCalled()
  expect(posts()).toEqual([])
})

it('sends the decision\'s time and the word, then the frame says it was told, and the ticket is read again', async () => {
  let overturned = false
  serve((path, method) => {
    if (method === 'POST') { overturned = true; return { body: { ok: true, id: ID, queued: true } } }
    return { body: detail({}, [decision(DECIDED_AT, 'Keep the old door'),
      ...(overturned ? [line('overturned', '2026-12-07T10:00:00.000+00:00', { decided_at: DECIDED_AT, text: 'not now' })] : [])]) }
  })
  render(<TicketView />)
  fireEvent.click(await screen.findByTestId('ticket-overturn'))
  fireEvent.change(screen.getByTestId('ticket-overturn-field'), { target: { value: ' not now ' } })
  fireEvent.click(screen.getByTestId('ticket-overturn-send'))
  expect((await screen.findByTestId('ticket-overturn-sent')).textContent).toMatch(/戻すよう伝えました|Told to undo it/)
  expect(posts()).toEqual([{ path: `/tickets/${ID}/overturn`, method: 'POST', body: { decided_at: DECIDED_AT, text: 'not now' } }])
  expect(screen.queryByTestId('ticket-overturn')).toBeNull()
  expect(screen.queryByTestId('ticket-overturn-box')).toBeNull()
  await waitFor(() => expect(calls.filter((call) => call.method === 'GET').length).toBeGreaterThan(1))
  expect(screen.getByTestId('ticket-overturn-sent')).toBeTruthy()          // it stays in place on this screen
})

it('sends an empty word when none is typed', async () => {
  serve((path, method) => (method === 'POST' ? { body: { ok: true, id: ID, queued: true } } : { body: detail({}, [decision(DECIDED_AT, 'Keep')]) }))
  render(<TicketView />)
  fireEvent.click(await screen.findByTestId('ticket-overturn'))
  fireEvent.click(screen.getByTestId('ticket-overturn-send'))
  await screen.findByTestId('ticket-overturn-sent')
  expect(posts()[0].body).toEqual({ decided_at: DECIDED_AT, text: '' })
})

it('keeps the field and says why when the backend refuses', async () => {
  serve((path, method) => (method === 'POST'
    ? { status: 409, body: { detail: { code: 'ticket_already_overturned', message: 'x' } } }
    : { body: detail({}, [decision(DECIDED_AT, 'Keep')]) }))
  render(<TicketView />)
  fireEvent.click(await screen.findByTestId('ticket-overturn'))
  fireEvent.change(screen.getByTestId('ticket-overturn-field'), { target: { value: 'again' } })
  fireEvent.click(screen.getByTestId('ticket-overturn-send'))
  expect((await screen.findByTestId('ticket-decided-error')).textContent).not.toBe('')
  expect(screen.getByTestId('ticket-overturn-field').value).toBe('again')
  expect(screen.queryByTestId('ticket-overturn-sent')).toBeNull()
})

it('puts a decision already overturned in the folded earlier decisions, with the time it was told', async () => {
  serve(() => ({ body: detail({}, [
    decision(DECIDED_AT, 'Old one'), line('overturned', '2026-12-07T10:00:00.000+00:00', { decided_at: DECIDED_AT, text: 'no' }),
    decision('2026-12-07T09:50:00.000+00:00', 'Live one')]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  expect(screen.getAllByTestId('ticket-decided').map((frame) => frame.dataset.at)).toEqual(['2026-12-07T09:50:00.000+00:00'])
  const fold = screen.getByTestId('ticket-decided-past')
  expect(fold.textContent).toContain('1')
  expect(screen.queryByTestId('ticket-decided-past-item')).toBeNull()
  fireEvent.click(fold)
  const item = screen.getByTestId('ticket-decided-past-item')
  expect(within(item).getByTestId('ticket-decided-what').textContent).toContain('Old one')
  expect(within(item).getByTestId('ticket-overturn-sent')).toBeTruthy()
  expect(within(item).getByTestId('ticket-overturn-word').textContent).toContain('no')
  expect(within(item).queryByTestId('ticket-overturn')).toBeNull()
})

it('offers no button on a closed ticket or one no tab holds, and still shows the decision', async () => {
  serve(() => ({ body: detail({ status: 'closed' }, [decision(DECIDED_AT, 'Keep')]) }))
  const { unmount } = render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  expect(screen.queryByTestId('ticket-overturn')).toBeNull()
  unmount()
  serve(() => ({ body: detail({ holder: '' }, [decision(DECIDED_AT, 'Keep')]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  expect(screen.queryByTestId('ticket-overturn')).toBeNull()
})

it('draws the line that asked for an undo among the lines by time', async () => {
  serve(() => ({ body: detail({}, [decision(DECIDED_AT, 'Keep'), line('overturned', '2026-12-07T10:00:00.000+00:00', { decided_at: DECIDED_AT, text: 'no' })]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided-past')
  expect(screen.getAllByTestId('ticket-entry').map((entry) => entry.dataset.kind)).toContain('overturned')
})

it('says in words about the undo, not the answer, when the request to undo did not arrive, and keeps the answer\'s words for an answer', async () => {
  serve(() => ({ body: detail({ attention: 'delivery', last_delivery: { result: 'refused', followed: false, overturn: true } }, [decision(DECIDED_AT, 'Keep')]) }))
  const { unmount } = render(<TicketView />)
  const problem = (await screen.findByTestId('ticket-problem')).textContent
  expect(problem).toMatch(/request to undo|戻すよう求めた/)
  expect(problem).not.toMatch(/answer|答え/)
  unmount()
  serve(() => ({ body: detail({ attention: 'delivery', last_delivery: { result: 'refused', followed: false, overturn: false } }) }))
  render(<TicketView />)
  expect((await screen.findByTestId('ticket-problem')).textContent).toContain('answer')
})

it('leaves the "now" out when a decision\'s frame stands for the very line it says, and shows both when they are different lines', async () => {
  const head = (nowAt) => ({ now: 'Keep the old door', now_at: nowAt, ask: null, tally: null })
  serve(() => ({ body: detail({ head: head(DECIDED_AT) }, [decision(DECIDED_AT, 'Keep the old door')]) }))
  const { unmount } = render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  expect(screen.queryByTestId('ticket-head-now')).toBeNull()
  unmount()
  serve(() => ({ body: detail({ head: head('2026-12-07T09:45:00.000+00:00') }, [decision(DECIDED_AT, 'Keep the old door'),
    line('added', '2026-12-07T09:45:00.000+00:00', { tab: 'ses_a', tab_title: 'client work', text: 'Keep the old door' })]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided')
  expect(screen.getByTestId('ticket-head-now')).toBeTruthy()
})

it('shows the "now" again once the decision it says is folded into the earlier decisions', async () => {
  serve(() => ({ body: detail({ head: { now: 'Old one', now_at: DECIDED_AT, ask: null, tally: null } }, [
    decision(DECIDED_AT, 'Old one'), line('overturned', '2026-12-07T10:00:00.000+00:00', { decided_at: DECIDED_AT, text: '' })]) }))
  render(<TicketView />)
  await screen.findByTestId('ticket-decided-past')
  expect(screen.getByTestId('ticket-head-now')).toBeTruthy()
})
