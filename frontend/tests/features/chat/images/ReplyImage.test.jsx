// @vitest-environment jsdom
//
// An image of a message that is a file on the host is shown by a smaller picture, made once and kept by one URL; the
// original is read by the preview only. A held picture stays by its path, so each test uses its own paths.
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, waitFor, act } from '@testing-library/react'
import MessageRenderer from '../../../../src/features/chat/MessageRenderer.jsx'
import { KEPT_IMAGE_LIMIT, loadShrunkImage, peekShrunkImage } from '../../../../src/features/chat/images/shrunkImages.js'
import { installFakePictures } from './fakePictures.js'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const show = (text, props = {}) => {
  const onOpenFile = vi.fn()
  return { ...render(<MessageRenderer text={text} onOpenFile={onOpenFile} {...props} />), onOpenFile }
}
const images = (container) => [...container.querySelectorAll('img.md-image')]
const settle = () => act(() => new Promise((resolve) => { setTimeout(resolve, 0) }))

describe('an image of a reply', () => {
  it('shows a large image by a smaller picture, and opens the file itself when tapped', async () => {
    const fake = installFakePictures({ '/srv/big/wide.png': { width: 3000, height: 2000 } })
    const { container, onOpenFile } = show('![the chart](/srv/big/wide.png)')
    await waitFor(() => expect(images(container)).toHaveLength(1))
    const [img] = images(container)
    expect(fake.drawn.map(({ width, height }) => [width, height])).toEqual([[1080, 720]])
    expect(fake.shownBlobs.get(img.getAttribute('src'))).toBe(fake.drawn[0].blob)
    expect(img.getAttribute('alt')).toBe('the chart')
    expect(img.getAttribute('loading')).toBe('lazy')
    fireEvent.click(img)
    expect(onOpenFile).toHaveBeenCalledWith('/srv/big/wide.png')
  })

  it('fits a tall image by its height, keeps a jpeg a jpeg, and shows a small image as it is', async () => {
    const fake = installFakePictures({
      '/srv/big/tall.jpg': { type: 'image/jpeg', width: 1170, height: 2560 },
      '/srv/big/small.gif': { type: 'image/gif', width: 300, height: 200 },
    })
    const { container } = show('![t](/srv/big/tall.jpg)\n\n![s](/srv/big/small.gif)')
    await waitFor(() => expect(images(container)).toHaveLength(2))
    expect(fake.drawn.map(({ width, height, type }) => [width, height, type])).toEqual([[585, 1280, 'image/jpeg']])
    expect(fake.shownBlobs.get(images(container)[1].getAttribute('src')).type).toBe('image/gif')
  })

  it('shrinks an image once, shown twice or come back to', async () => {
    const fake = installFakePictures({ '/srv/once/a.png': { etag: 'one', width: 3000, height: 2000 } })
    const first = show('![a](/srv/once/a.png)\n\n![again](/srv/once/a.png)')
    await waitFor(() => expect(images(first.container)).toHaveLength(2))
    const [url, same] = images(first.container).map((img) => img.getAttribute('src'))
    expect(same).toBe(url)
    expect(fake.asked).toEqual(['/srv/once/a.png'])
    first.unmount()
    // the conversation opened again: the held picture is there on the first render
    const back = show('![a](/srv/once/a.png)')
    expect(images(back.container)[0].getAttribute('src')).toBe(url)
    await waitFor(() => expect(fake.cancel).toHaveBeenCalled())
    expect(fake.decoded).toHaveLength(1)
    expect(fake.revoked).toEqual([])
  })

  it('draws a new picture for a file written again, and shows the description once it cannot be opened', async () => {
    const files = { '/srv/again/a.png': { etag: 'one', width: 3000, height: 2000 } }
    const fake = installFakePictures(files)
    const first = await loadShrunkImage('/srv/again/a.png')
    files['/srv/again/a.png'] = { etag: 'two', width: 2000, height: 3000 }
    const second = await loadShrunkImage('/srv/again/a.png')
    expect(second).not.toBe(first)
    expect(fake.revoked).toEqual([first])
    files['/srv/again/a.png'] = { status: 502 }
    expect(await loadShrunkImage('/srv/again/a.png')).toBe(second)
    files['/srv/again/a.png'] = { status: 'unreachable' }
    expect(await loadShrunkImage('/srv/again/a.png')).toBe(second)
    files['/srv/again/a.png'] = { status: 404 }
    const { container } = show('![gone now](/srv/again/a.png)')
    await waitFor(() => expect(container.querySelector('.md-image-missing')?.textContent).toBe('🖼 gone now'))
    expect(images(container)).toEqual([])
    expect(peekShrunkImage('/srv/again/a.png')).toBeNull()
  })

  it('shows the description, never the original, for an image that cannot be decoded', async () => {
    installFakePictures({ '/srv/bad/a.png': {} })
    const { container } = show('![broken](/srv/bad/a.png)')
    await waitFor(() => expect(container.querySelector('.md-image-missing')?.textContent).toBe('🖼 broken'))
    expect(container.querySelector('img')).toBeNull()
  })

  it('holds a limited number of pictures, giving up the one unused for longest', async () => {
    const fake = installFakePictures({}, { etag: 'same', width: 10, height: 10 })
    for (let i = 0; i < KEPT_IMAGE_LIMIT; i += 1) await loadShrunkImage(`/srv/many/${i}.png`)
    await loadShrunkImage('/srv/many/0.png') // used again, so it stays
    await loadShrunkImage('/srv/many/last.png')
    expect(peekShrunkImage('/srv/many/0.png')).not.toBeNull()
    expect(peekShrunkImage('/srv/many/1.png')).toBeNull()
    expect(fake.revoked.length).toBeGreaterThan(0)
  })

  it('reads an image only once its place comes near the screen', async () => {
    const watchers = []
    vi.stubGlobal('IntersectionObserver', class {
      constructor(callback, options) { watchers.push({ callback, options }) }
      observe() {}
      disconnect() {}
    })
    const fake = installFakePictures({ '/srv/far/a.png': { width: 10, height: 10 } })
    const { container } = render(<div className="messages"><MessageRenderer text="![a](/srv/far/a.png)" onOpenFile={() => {}} /></div>)
    await settle()
    expect(fake.asked).toEqual([])
    expect(watchers[0].options.root).toBe(container.querySelector('.messages'))
    act(() => watchers[0].callback([{ isIntersecting: true }]))
    await waitFor(() => expect(images(container)).toHaveLength(1))
  })

  it('leaves the image of a note as it was', () => {
    const { container } = show('![a](/srv/note/a.png)', { asWritten: true })
    expect(images(container)[0].getAttribute('src')).toContain('/file/raw?path=%2Fsrv%2Fnote%2Fa.png')
  })
})
