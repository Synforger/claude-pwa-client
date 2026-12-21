// @vitest-environment jsdom
//
// Escape in a window of Deck (the list's) closes that window only; the Deck screen, which listens for Escape on `window`, stays open until the next Escape.
import { describe, it, expect, afterEach } from 'vitest'
import { render, cleanup, fireEvent, screen } from '@testing-library/react'
import { useState } from 'react'
import { useEscape } from '../../../src/_common/useEscape.js'
import RowDialog from '../../../src/features/deck/RowDialog.jsx'

afterEach(cleanup)

const t = (key) => key

/** A screen that closes on Escape as the Deck screen does, with one window open over it. */
function Screen({ windowOf }) {
  const [isOpen, setIsOpen] = useState(true)
  const [shown, setShown] = useState(true)
  useEscape(() => setShown(false))
  if (!shown) return null
  return <div data-testid="screen">{isOpen && windowOf(() => setIsOpen(false))}</div>
}

const LIST_WINDOW = (onClose) => <RowDialog title="Deadline" testId="window" codes={[]} onClose={onClose} t={t} foot={null}><input data-testid="field" /></RowDialog>

describe('Escape in a window of Deck', () => {
  it('closes the window of the list and leaves the screen, and the next Escape closes the screen', () => {
    render(<Screen windowOf={LIST_WINDOW} />)
    fireEvent.keyDown(screen.getByTestId('window'), { key: 'Escape' })
    expect(screen.queryByTestId('window')).toBeNull()
    expect(screen.getByTestId('screen')).toBeTruthy()
    fireEvent.keyDown(screen.getByTestId('screen'), { key: 'Escape' })
    expect(screen.queryByTestId('screen')).toBeNull()
  })
})
