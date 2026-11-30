// @vitest-environment jsdom
//
// 返事の中の画像 (= `![説明](出どころ)`)。 Mac の path は backend の画像の口から読み、 http / https はそのまま出す。
// 埋め込み (= data:) と相対の path は出さずに説明の文字を出す。 押すと、 Mac の画像は file のプレビューで開く。
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, waitFor } from '@testing-library/react'
import MessageRenderer, { imageSource } from '../../../src/features/chat/MessageRenderer.jsx'
import { apiUrl } from '../../../src/_common/api.js'
import { installFakePictures } from './images/fakePictures.js'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

// every path is a small image the backend opens
const anyImage = () => installFakePictures({}, { width: 10, height: 10 })
const shownImage = async (container) => {
  await waitFor(() => expect(container.querySelector('img.md-image')).not.toBeNull())
  return container.querySelector('img.md-image')
}

const raw = (path) => apiUrl(`/file/raw?path=${encodeURIComponent(path)}`)

describe('imageSource — where an image is read from', () => {
  it('reads a path on the Mac through the image endpoint', () => {
    expect(imageSource('/srv/shared/shot.png')).toBe(raw('/srv/shared/shot.png'))
    expect(imageSource('~/Pictures/a b.png')).toBe(raw('~/Pictures/a b.png'))
    expect(imageSource('file:///srv/shared/a%20b.png')).toBe(raw('/srv/shared/a b.png'))
  })

  it('keeps an http or https address as it is', () => {
    expect(imageSource('https://example.com/a.png')).toBe('https://example.com/a.png')
    expect(imageSource('http://example.com/a.png')).toBe('http://example.com/a.png')
  })

  it('shows nothing for an embedded image, a relative path, a protocol-relative address or a script', () => {
    expect(imageSource('data:image/png;base64,AAAA')).toBe('')
    expect(imageSource('images/a.png')).toBe('')
    expect(imageSource('//example.com/a.png')).toBe('')
    expect(imageSource('javascript:alert(1)')).toBe('')
    expect(imageSource('')).toBe('')
  })
})

describe('images in a message', () => {
  it('shows a Mac image and opens it in the file preview when tapped', async () => {
    const fake = anyImage()
    const onOpenFile = vi.fn()
    const { container } = render(
      <MessageRenderer text={'the chart:\n\n![chart](/srv/shared/chart.png)'} onOpenFile={onOpenFile} />)
    const img = await shownImage(container)
    expect(fake.asked).toEqual(['/srv/shared/chart.png'])
    expect(img.getAttribute('alt')).toBe('chart')
    fireEvent.click(img)
    expect(onOpenFile).toHaveBeenCalledWith('/srv/shared/chart.png')
  })

  it('shows a web image and opens it in a new tab when tapped', () => {
    const open = vi.spyOn(window, 'open').mockImplementation(() => null)
    const { container } = render(<MessageRenderer text="![logo](https://example.com/logo.png)" onOpenFile={() => {}} />)
    const img = container.querySelector('img.md-image')
    expect(img.getAttribute('src')).toBe('https://example.com/logo.png')
    fireEvent.click(img)
    expect(open).toHaveBeenCalledWith('https://example.com/logo.png', '_blank', 'noreferrer')
    open.mockRestore()
  })

  it('reads a web image without telling its site the address of the screen', () => {
    const { container } = render(<MessageRenderer text="![logo](https://example.com/logo.png)" onOpenFile={() => {}} />)
    expect(container.querySelector('img.md-image').getAttribute('referrerpolicy')).toBe('no-referrer')
  })

  it('names the host of a web image on it', () => {
    const text = '![a harbour](https://m.example.com:8443/photos/harbour.png?size=large)'
    const { container } = render(<MessageRenderer text={text} onOpenFile={() => {}} />)
    expect(container.querySelector('.md-image-domain').textContent).toBe('m.example.com')
    expect(container.querySelector('.md-image-domain').parentElement.querySelector('img.md-image')).not.toBeNull()
  })

  it('names no host on an image of the host, by its smaller picture or as written', async () => {
    anyImage()
    const shrunk = render(<MessageRenderer text="![chart](~/shots/chart.png)" onOpenFile={() => {}} />)
    await shownImage(shrunk.container)
    expect(shrunk.container.querySelector('.md-image-domain')).toBeNull()
    const written = render(<MessageRenderer text="![chart](~/shots/chart.png)" onOpenFile={() => {}} asWritten />)
    expect(written.container.querySelector('img.md-image')).not.toBeNull()
    expect(written.container.querySelector('.md-image-domain')).toBeNull()
  })

  it('leaves no host name where a web image cannot be read', () => {
    const { container } = render(<MessageRenderer text="![gone](https://example.com/gone.png)" onOpenFile={() => {}} />)
    fireEvent.error(container.querySelector('img.md-image'))
    expect(container.querySelector('.md-image-domain')).toBeNull()
    expect(container.querySelector('.md-image-missing').textContent).toBe('🖼 gone')
  })

  it('shows the description instead of an embedded image', () => {
    const { container } = render(<MessageRenderer text="![a dot](data:image/png;base64,AAAA)" onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('.md-image-missing').textContent).toBe('🖼 a dot')
  })

  it('shows the description when the image cannot be read', async () => {
    anyImage()
    const { container } = render(<MessageRenderer text="![gone](/srv/shared/broken.png)" onOpenFile={() => {}} />)
    fireEvent.error(await shownImage(container))
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('.md-image-missing').textContent).toBe('🖼 gone')
  })
})

// The conversion to HTML percent-encodes a destination before the screen sees it (`写` arrives as `%E5%86%99`), so each
// row sets what is written beside the path the image has to be read from.
describe('the path of an image written bare on a line of its own', () => {
  it('shows the image and opens it in the file preview when tapped', async () => {
    const fake = anyImage()
    const onOpenFile = vi.fn()
    const { container } = render(
      <MessageRenderer text={'A: the background\n\n~/out/A.png\n\nlooks right'} onOpenFile={onOpenFile} />)
    const img = await shownImage(container)
    expect(fake.asked).toEqual(['~/out/A.png'])
    expect(img.getAttribute('alt')).toBe('A.png')
    expect(container.textContent).toContain('looks right')
    fireEvent.click(img)
    expect(onOpenFile).toHaveBeenCalledWith('~/out/A.png')
  })

  it('shows it on a line inside a paragraph and keeps the other lines', async () => {
    const fake = anyImage()
    const { container } = render(<MessageRenderer text={'the result:\n~/out/b.JPG'} />)
    await shownImage(container)
    expect(fake.asked).toEqual(['~/out/b.JPG'])
    expect(container.textContent).toContain('the result:')
  })

  it('keeps a path inside a sentence and a path that is not an image as links', () => {
    anyImage()
    const { container } = render(
      <MessageRenderer text={'see ~/out/A.png for it\n\n~/out/notes.md'} />)
    expect(container.querySelector('img.md-image')).toBeNull()
    expect([...container.querySelectorAll('.file-link')].map((el) => el.textContent))
      .toEqual(['~/out/A.png', '~/out/notes.md'])
  })
})

describe('the path of an image, from what is written to what is asked of the backend', () => {
  it.each([
    ['Japanese under the home', '![a](~/shots/クライアント/x.png)', '~/shots/クライアント/x.png'],
    ['Japanese from the root', '![a](/srv/写し/x.png)', '/srv/写し/x.png'],
    ['Japanese by a named destination', '![a][r]\n\n[r]: /srv/写し/r.png', '/srv/写し/r.png'],
    ['letters only', '![a](/srv/shots/x.png)', '/srv/shots/x.png'],
    ['spaces', '![a](</srv/two words/x.png>)', '/srv/two words/x.png'],
    ['a percent sign', '![a](/srv/100%/x.png)', '/srv/100%/x.png'],
    ['a percent sign before two digits', '![a](/srv/a%20b.png)', '/srv/a%20b.png'],
    ['a file URL', '![a](file:///srv/写し/a%20b.png)', '/srv/写し/a b.png'],
  ])('%s', async (_name, written, path) => {
    const fake = anyImage()
    const onOpenFile = vi.fn()
    const { container } = render(<MessageRenderer text={written} onOpenFile={onOpenFile} />)
    fireEvent.click(await shownImage(container))
    expect(onOpenFile).toHaveBeenCalledWith(path)
    // each row asks for a path of its own kind once; one asked before is answered with the held picture
    expect(fake.asked.every((asked) => asked === path)).toBe(true)
  })

  it('writes the address of a note\'s image with the path encoded once', () => {
    const { container } = render(<MessageRenderer text="![a](/srv/写し/x.png)" onOpenFile={() => {}} asWritten />)
    expect(container.querySelector('img.md-image').getAttribute('src')).toBe(raw('/srv/写し/x.png'))
  })

  it('leaves a web image and a link that shares a named destination as written', async () => {
    const fake = anyImage()
    const text = '![w](https://example.com/a%20b.png)\n\n![a][r] and [the file][r]\n\n[r]: /srv/shots/r.png'
    const { container } = render(<MessageRenderer text={text} onOpenFile={() => {}} />)
    await waitFor(() => expect(container.querySelectorAll('img')).toHaveLength(2))
    expect(container.querySelector('img').getAttribute('src')).toBe('https://example.com/a%20b.png')
    expect(fake.asked).toEqual(['/srv/shots/r.png'])
    expect(container.querySelector('a').getAttribute('href')).toBe('/srv/shots/r.png')
  })
})
