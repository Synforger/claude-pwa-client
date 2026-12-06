// @vitest-environment jsdom
//
// The ⚠ line under an account that is logged in to the same login as another account of the settings.
import { describe, it, expect, afterEach, beforeEach } from 'vitest'
import { render, cleanup } from '@testing-library/react'
import SameLoginNote from '../../src/_common/SameLoginNote.jsx'
import { setLang } from '../../src/state/locale.js'

const ACCOUNTS = [{ id: 'personal', display_name: '個人' }, { id: 'work', display_name: '会社' }]

beforeEach(() => setLang('ja'))
afterEach(cleanup)

describe('SameLoginNote', () => {
  it('names the other account with a ⚠', () => {
    const { getByTestId } = render(<SameLoginNote ids={['work']} accounts={ACCOUNTS} className="warn-x" />)
    expect(getByTestId('same-login-note').textContent).toBe('⚠ 会社 と同じ口座でログインしています')
    expect(getByTestId('same-login-note').className).toBe('warn-x')
  })

  it('can be a span, for inside a button', () => {
    const { getByTestId } = render(<SameLoginNote ids={['work']} accounts={ACCOUNTS} as="span" />)
    expect(getByTestId('same-login-note').tagName).toBe('SPAN')
  })

  it('names every account that shares the login', () => {
    const { getByTestId } = render(<SameLoginNote ids={['personal', 'work']} accounts={ACCOUNTS} />)
    expect(getByTestId('same-login-note').textContent).toContain('個人 / 会社')
  })

  it('says it in English too, and falls back to the id of an account the list does not name', () => {
    setLang('en')
    const { getByTestId } = render(<SameLoginNote ids={['gone']} accounts={ACCOUNTS} />)
    expect(getByTestId('same-login-note').textContent).toBe('⚠ Logged in to the same account as gone')
  })

  it('shows nothing when no other account shares the login, or when the field is missing', () => {
    for (const ids of [[], undefined, null, 'work']) {
      const { queryByTestId, unmount } = render(<SameLoginNote ids={ids} accounts={ACCOUNTS} />)
      expect(queryByTestId('same-login-note')).toBeNull()
      unmount()
    }
  })
})
