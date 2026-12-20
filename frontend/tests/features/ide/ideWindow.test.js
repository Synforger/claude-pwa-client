// @vitest-environment jsdom
import { describe, it, expect, beforeEach } from 'vitest'

import { ideWindow } from '../../../src/features/ide/ideWindow.js'

const open = url => window.history.replaceState({}, '', url)

describe('the VS Code window of a screen', () => {
  beforeEach(() => { sessionStorage.clear(); open('/') })

  it('is read from the address the extension opened, and kept when the address loses it', () => {
    open('/?ide_window=w-1&ide_name=my%20project')
    expect(ideWindow()).toEqual({ id: 'w-1', name: 'my project' })
    open('/')
    expect(ideWindow()).toEqual({ id: 'w-1', name: 'my project' })
  })

  it('is none on a screen opened any other way', () => {
    open('/?ses=ses_a')
    expect(ideWindow()).toBeNull()
  })
})
