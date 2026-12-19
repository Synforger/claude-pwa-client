// @vitest-environment jsdom
//
// Closing a tier from the list: the ⋯ menu entry shows only on a tab placed for a tier, pressing it asks the backend what
// closing would do (a look, nothing changed) and shows the card; only "close" asks for real, with the screen's evidence.
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, cleanup, fireEvent, waitFor } from '@testing-library/react'

vi.mock('../../../src/_common/api.js', () => ({ apiFetch: vi.fn() }))
import { apiFetch } from '../../../src/_common/api.js'
import { setLang } from '../../../src/state/locale.js'
import { TierCloseMenuItem } from '../../../src/features/session-drawer/TierCloseMenuItem.jsx'
import { TierCloseCard } from '../../../src/features/session-drawer/TierCloseCard.jsx'
import { cancelTierClose, getSnapshot } from '../../../src/features/session-drawer/tierCloseStore.js'

const tab = (over = {}) => ({ id: 'ses_t', title: 'Deck', tier_tab: 'tiers/AP/tiers/Deck', ...over })
const CARD = { dry_run: true, tabs: 4, hidden: 12, permanent: 2, assigned_elsewhere: ['work#3', 'work#9'], closed_below: 2, stops_first: 3, destination: 'agents/a/_archive/Deck' }
const answer = (body, ok = true) => Promise.resolve({ ok, status: ok ? 200 : 409, json: () => Promise.resolve(body) })
const sentForm = (call) => Object.fromEntries(call[1].body.entries())

beforeEach(() => { apiFetch.mockReset(); setLang('ja') })
afterEach(() => { cancelTierClose(); cleanup() })

describe('the menu entry', () => {
  it('shows on a tab placed for a tier, and on no other tab', () => {
    expect(render(<TierCloseMenuItem session={tab()} />).queryByTestId('session-tier-close')).not.toBeNull()
    cleanup()
    for (const session of [tab({ tier_tab: null }), tab({ tier_tab: undefined })]) {
      expect(render(<TierCloseMenuItem session={session} />).queryByTestId('session-tier-close')).toBeNull()
      cleanup()
    }
  })

  it('only opens the card: it asks for a look, and closes nothing', async () => {
    apiFetch.mockReturnValue(answer(CARD))
    const onOpen = vi.fn()
    const { getByTestId } = render(<><TierCloseMenuItem session={tab()} onOpen={onOpen} /><TierCloseCard /></>)
    fireEvent.click(getByTestId('session-tier-close'))
    await waitFor(() => expect(getSnapshot().phase).toBe('ready'))
    expect(onOpen).toHaveBeenCalledTimes(1)
    expect(apiFetch).toHaveBeenCalledTimes(1)
    expect(apiFetch.mock.calls[0][0]).toBe('/tiers/close')
    expect(sentForm(apiFetch.mock.calls[0])).toEqual({ tab: 'ses_t', evidence: 'operator-door', dry_run: 'true' })
  })
})

describe('the card', () => {
  it('lists what the close takes: tabs, rows, standing rows, rows that change hands, and where the folder goes', async () => {
    apiFetch.mockReturnValue(answer(CARD))
    const { getByTestId, findByText } = render(<><TierCloseMenuItem session={tab()} /><TierCloseCard /></>)
    fireEvent.click(getByTestId('session-tier-close'))
    await findByText('agents/a/_archive/Deck')
    const text = getByTestId('tier-close-card').textContent
    expect(text).toContain('Deck')
    for (const line of ['止めるタブ', '4', '帳面で隠す行', '12', 'うち常設の行', '2', '残す行', '2', '先に閉じた下の段', 'いま動いている claude']) expect(text).toContain(line)
  })

  it.each([['archived', 'folder は片付け済みなので移しません'], ['missing', 'folder が無いので移しません']])(
    'says in one line that a %s folder is not moved, and shows no destination', async (folderState, line) => {
      apiFetch.mockReturnValue(answer({ ...CARD, destination: null, folder_state: folderState, move_skipped: true }))
      const { getByTestId, findByTestId, queryByText } = render(<><TierCloseMenuItem session={tab()} /><TierCloseCard /></>)
      fireEvent.click(getByTestId('session-tier-close'))
      expect((await findByTestId('tier-close-move-skipped')).textContent).toBe(line)
      expect(queryByText('folder の行き先')).toBeNull()
    })

  it('asks for real only when "close" is pressed, then goes away', async () => {
    apiFetch.mockReturnValue(answer(CARD))
    const { getByTestId, findByTestId, queryByTestId } = render(<><TierCloseMenuItem session={tab()} /><TierCloseCard /></>)
    fireEvent.click(getByTestId('session-tier-close'))
    fireEvent.click(await findByTestId('tier-close-confirm'))
    await waitFor(() => expect(queryByTestId('tier-close-card')).toBeNull())
    expect(apiFetch).toHaveBeenCalledTimes(2)
    expect(sentForm(apiFetch.mock.calls[1])).toEqual({ tab: 'ses_t', evidence: 'operator-door', dry_run: 'false' })
  })

  it('cancelling asks nothing more and closes nothing', async () => {
    apiFetch.mockReturnValue(answer(CARD))
    const { getByTestId, findByTestId, queryByTestId, getByText } = render(<><TierCloseMenuItem session={tab()} /><TierCloseCard /></>)
    fireEvent.click(getByTestId('session-tier-close'))
    await findByTestId('tier-close-confirm')
    fireEvent.click(getByText('やめる'))
    expect(queryByTestId('tier-close-card')).toBeNull()
    expect(apiFetch).toHaveBeenCalledTimes(1)
  })

  it('shows the refusal of the look as it is, with no close button, and asks nothing for real', async () => {
    apiFetch.mockReturnValue(answer({ detail: { code: 'tier_close_refused', message: 'guard が断りました: uncommitted work' } }, false))
    const { getByTestId, findByTestId, queryByTestId } = render(<><TierCloseMenuItem session={tab()} /><TierCloseCard /></>)
    fireEvent.click(getByTestId('session-tier-close'))
    expect((await findByTestId('tier-close-error')).textContent).toBe('guard が断りました: uncommitted work')
    expect(queryByTestId('tier-close-confirm')).toBeNull()
    expect(apiFetch).toHaveBeenCalledTimes(1)
  })

  it('shows the refusal of the real close and keeps the card until it is dismissed', async () => {
    apiFetch.mockReturnValueOnce(answer(CARD)).mockReturnValueOnce(answer({ detail: { message: 'the destination exists' } }, false))
    const { getByTestId, findByTestId, getByText } = render(<><TierCloseMenuItem session={tab()} /><TierCloseCard /></>)
    fireEvent.click(getByTestId('session-tier-close'))
    fireEvent.click(await findByTestId('tier-close-confirm'))
    expect((await findByTestId('tier-close-error')).textContent).toBe('the destination exists')
    fireEvent.click(getByText('戻る'))
    expect(getSnapshot().phase).toBe('idle')
  })
})
