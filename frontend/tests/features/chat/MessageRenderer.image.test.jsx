// @vitest-environment jsdom
//
// 返事の中の画像 (= `![説明](出どころ)`)。 Mac の path は backend の画像の口から読み、 http / https はそのまま出す。
// 埋め込み (= data:) と相対の path は出さずに説明の文字を出す。 押すと、 Mac の画像は file のプレビューで開く。
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, waitFor } from '@testing-library/react'
import MessageRenderer, { imageSource, AUTO_IMAGE_LIMIT } from '../../../src/features/chat/MessageRenderer.jsx'
import { apiUrl } from '../../../src/_common/api.js'
import { installFakePictures } from './images/fakePictures.js'
import { setLang } from '../../../src/state/locale.js'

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

  it('keeps a path that is not an image as a link', () => {
    anyImage()
    const { container } = render(<MessageRenderer text={'~/out/notes.md\n\nsee ~/out/notes.md for it'} />)
    expect(container.querySelector('img')).toBeNull()
    expect([...container.querySelectorAll('.file-link')].map((el) => el.textContent))
      .toEqual(['~/out/notes.md', '~/out/notes.md'])
  })
})

// What a reply draws by itself from a path, counted as the <img> in the screen and read in the order the paths come.
const drawnPaths = async (text, count, props = {}) => {
  const fake = anyImage()
  const { container } = render(<MessageRenderer text={text} onOpenFile={() => {}} {...props} />)
  await waitFor(() => expect(container.querySelectorAll('img.md-image')).toHaveLength(count))
  return { container, fake, links: [...container.querySelectorAll('.file-link')].map((el) => el.textContent) }
}
const alts = (container) => [...container.querySelectorAll('img.md-image')].map((img) => img.getAttribute('alt'))

describe('an image path written in the three ways an agent writes a path', () => {
  it('draws a path in backticks that is a line of its own, and no link stays', async () => {
    const { container, links } = await drawnPaths('the shot:\n\n`~/out/a.png`\n\nlooks right', 1)
    expect(alts(container)).toEqual(['a.png'])
    expect(links).toEqual([])
    expect(container.textContent).toContain('looks right')
  })

  it('draws a line of its own that stands among lines with links, backticks and bold', async () => {
    const text = 'see `~/out/notes.md` and **this**\n~/out/b.png\nand [the page](https://example.com)'
    const { container, links } = await drawnPaths(text, 1)
    expect(alts(container)).toEqual(['b.png'])
    expect(links).toEqual(['~/out/notes.md'])
    expect(container.querySelector('a').getAttribute('href')).toBe('https://example.com')
    expect(container.textContent).toContain('and the page')
  })

  it('draws a backticked line of its own that stands among other lines, and keeps a hard break', async () => {
    const { container } = await drawnPaths('first  \n`~/out/c.PNG`  \nlast', 1)
    expect(alts(container)).toEqual(['c.PNG'])
    expect(container.querySelectorAll('br')).toHaveLength(2)
  })

  it('keeps a path in backticks inside a sentence as a link and draws it under the paragraph', async () => {
    const { container, fake, links } = await drawnPaths('the shot is `~/out/a.png` as asked.\n\nnext paragraph', 1)
    expect(links).toEqual(['~/out/a.png'])
    expect(fake.asked).toEqual(['~/out/a.png'])
    const paragraphs = [...container.querySelectorAll('p')]
    expect(paragraphs[0].textContent).toBe('the shot is ~/out/a.png as asked.')
    expect(paragraphs[1].querySelector('img.md-image')).not.toBeNull()
    expect(paragraphs[2].textContent).toBe('next paragraph')
  })

  it('keeps a path without backticks inside a sentence as a link and draws it under the paragraph', async () => {
    const { container, links } = await drawnPaths('see ~/out/a.png for it, and ~/out/b.webp now', 2)
    expect(links).toEqual(['~/out/a.png', '~/out/b.webp'])
    expect(alts(container)).toEqual(['a.png', 'b.webp'])
    expect(container.querySelector('p').textContent).toBe('see ~/out/a.png for it, and ~/out/b.webp now')
  })

  it('draws a path a Japanese word follows without a blank, and not one a longer ASCII name goes on from', async () => {
    const { container } = await drawnPaths('絵は~/out/箱庭/a.pngを見て、~/out/b.pngx は別', 1)
    expect(alts(container)).toEqual(['a.png'])
  })

  it('draws the images of a sentence that stands in a list item, under it', async () => {
    const { container } = await drawnPaths('- the shot is `~/out/a.png`\n- nothing here', 1)
    expect(container.querySelectorAll('li')).toHaveLength(2)
    expect(container.querySelector('li img.md-image')).not.toBeNull()
  })

  it('opens the file preview when a drawn image is tapped, as a written image does', async () => {
    const onOpenFile = vi.fn()
    const { container } = await drawnPaths('the shot is `~/out/a.png` as asked', 1, { onOpenFile })
    fireEvent.click(container.querySelector('img.md-image'))
    expect(onOpenFile).toHaveBeenCalledWith('~/out/a.png')
  })

  it('shows the name of the file where the image cannot be read, as a written image does', async () => {
    const { container } = await drawnPaths('~/out/gone.png', 1)
    fireEvent.error(container.querySelector('img.md-image'))
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('.md-image-missing').textContent).toBe('🖼 gone.png')
  })
})

describe('how many images a reply draws from paths', () => {
  const paths = (count) => Array.from({ length: count }, (_, i) => `~/out/p${i + 1}.png`)

  it('draws the first four and leaves the fifth on as a link, whether the paths are lines or in sentences', async () => {
    const lines = paths(AUTO_IMAGE_LIMIT + 1).join('\n\n')
    const byLines = await drawnPaths(lines, AUTO_IMAGE_LIMIT)
    expect(alts(byLines.container)).toEqual(['p1.png', 'p2.png', 'p3.png', 'p4.png'])
    expect(byLines.links).toEqual(['~/out/p5.png'])
    cleanup()
    const inSentences = await drawnPaths(paths(AUTO_IMAGE_LIMIT + 1).map((path) => `it is \`${path}\` here`).join('\n\n'), AUTO_IMAGE_LIMIT)
    expect(alts(inSentences.container)).toEqual(['p1.png', 'p2.png', 'p3.png', 'p4.png'])
    expect(inSentences.links).toHaveLength(AUTO_IMAGE_LIMIT + 1)
  })

  it('counts the paths of one paragraph together, lines and sentence alike', async () => {
    const { container, links } = await drawnPaths('~/out/p1.png\n~/out/p2.png\nboth ~/out/p3.png and ~/out/p4.png and ~/out/p5.png', AUTO_IMAGE_LIMIT)
    expect(alts(container)).toEqual(['p1.png', 'p2.png', 'p3.png', 'p4.png'])
    expect(links).toEqual(['~/out/p3.png', '~/out/p4.png', '~/out/p5.png'])
  })

  it('draws a path said twice once, and the second stays a link', async () => {
    const { container, links } = await drawnPaths('`~/out/a.png`\n\nagain `~/out/a.png` and ~/out/a.png', 1)
    expect(alts(container)).toEqual(['a.png'])
    expect(links).toEqual(['~/out/a.png', '~/out/a.png'])
  })

  it('does not count an image written as ![](…), and puts no limit on it', async () => {
    const written = paths(AUTO_IMAGE_LIMIT + 2).map((path) => `![w](${path})`).join('\n\n')
    const { container } = await drawnPaths(`${written}\n\n~/out/q1.png\n\n~/out/q2.png\n\n~/out/q3.png\n\n~/out/q4.png\n\n~/out/q5.png`, AUTO_IMAGE_LIMIT + 2 + AUTO_IMAGE_LIMIT)
    expect(alts(container).filter((alt) => alt === 'w')).toHaveLength(AUTO_IMAGE_LIMIT + 2)
    expect(alts(container).filter((alt) => /^q\d\.png$/.test(alt))).toHaveLength(AUTO_IMAGE_LIMIT)
  })
})

describe('what does not become an image', () => {
  it('leaves a path inside a code block as it is', () => {
    anyImage()
    const text = '```\n~/out/a.png\n```\n\n```sh\nopen ~/out/b.png\n```'
    const { container } = render(<MessageRenderer text={text} onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
  })

  it('leaves a path that is not an image as a link, alone or in a sentence', () => {
    anyImage()
    const text = '~/out/notes.md\n\n`~/out/data.png.bak`\n\nsee ~/out/notes.md and `~/out/report.pdf` and ~/out/a.png.bak'
    const { container } = render(<MessageRenderer text={text} onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelectorAll('.file-link').length).toBeGreaterThanOrEqual(5)
  })

  it('draws no image from a path that is not on the Mac', () => {
    anyImage()
    const { container } = render(<MessageRenderer text={'out/a.png\n\nsee out/b.png and https://example.com/shots/c.png'} onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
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

// The mark of an image the backend does not give says why, read once from the status the same address answers with.
describe('why an image on the Mac is not shown', () => {
  const markOf = (container) => container.querySelector('.md-image-missing')
  afterEach(() => setLang('ja'))

  it.each([
    ['ja', 403, '🖼 shot — この場所の絵は出せません'],
    ['ja', 404, '🖼 shot — 絵の file がありません'],
    ['en', 403, "🖼 shot — This location's images cannot be shown"],
    ['en', 404, '🖼 shot — The image file is missing'],
  ])('says it in %s for a %i', async (lang, status, label) => {
    setLang(lang)
    const path = `/srv/outside/why-${lang}-${status}.png`
    const fake = installFakePictures({ [path]: { status } })
    const { container } = render(<MessageRenderer text={`![shot](${path})`} onOpenFile={() => {}} />)
    await waitFor(() => expect(markOf(container).textContent).toBe(label))
    expect(container.querySelector('img')).toBeNull()
    // the read of the picture, and the one read for the reason
    expect(fake.asked).toEqual([path, path])
  })

  it('keeps the plain mark when the backend is out of reach or fails on its own side', async () => {
    setLang('ja')
    const down = installFakePictures({ '/srv/why/down.png': { status: 'unreachable' } })
    const first = render(<MessageRenderer text="![down](/srv/why/down.png)" onOpenFile={() => {}} />)
    await waitFor(() => expect(down.asked).toHaveLength(2))
    await waitFor(() => expect(markOf(first.container)).not.toBeNull())
    expect(markOf(first.container).textContent).toBe('🖼 down')
    cleanup()
    const broken = installFakePictures({ '/srv/why/broken.png': { status: 500 } })
    const second = render(<MessageRenderer text="![broken](/srv/why/broken.png)" onOpenFile={() => {}} />)
    await waitFor(() => expect(broken.asked).toHaveLength(2))
    expect(markOf(second.container).textContent).toBe('🖼 broken')
  })

  it('asks for the reason once, and not again when the message is drawn again', async () => {
    setLang('ja')
    const fake = installFakePictures({ '/srv/outside/once.png': { status: 403 } })
    const onOpenFile = () => {}
    const { container, rerender } = render(<MessageRenderer text="![once](/srv/outside/once.png)" onOpenFile={onOpenFile} />)
    await waitFor(() => expect(markOf(container).textContent).toBe('🖼 once — この場所の絵は出せません'))
    rerender(<MessageRenderer text="![once](/srv/outside/once.png)" onOpenFile={onOpenFile} />)
    expect(markOf(container).textContent).toBe('🖼 once — この場所の絵は出せません')
    expect(fake.asked).toEqual(['/srv/outside/once.png', '/srv/outside/once.png'])
  })

  it('asks once for an image shown as it is written, after it failed to load', async () => {
    setLang('ja')
    const fake = installFakePictures({ '/srv/outside/written.png': { status: 404 } })
    const { container } = render(<MessageRenderer text="![written](/srv/outside/written.png)" onOpenFile={() => {}} asWritten />)
    expect(fake.asked).toEqual([])
    fireEvent.error(container.querySelector('img.md-image'))
    await waitFor(() => expect(markOf(container).textContent).toBe('🖼 written — 絵の file がありません'))
    expect(fake.asked).toEqual(['/srv/outside/written.png'])
  })

  it('asks nothing for a web image that cannot be read', () => {
    setLang('ja')
    const fake = installFakePictures({})
    const { container } = render(<MessageRenderer text="![gone](https://example.com/gone.png)" onOpenFile={() => {}} />)
    fireEvent.error(container.querySelector('img.md-image'))
    expect(markOf(container).textContent).toBe('🖼 gone')
    expect(fake.asked).toEqual([])
  })
})

describe('the path of an image that holds blanks', () => {
  const SPACED = '~/shots/two words/a b.png'
  const FULL_WIDTH = '~/写し/絵\u3000の　図 1.png'

  it.each([
    ['a line of its own', SPACED],
    ['a line of its own in backticks', `\`${SPACED}\``],
    ['a line of its own among other lines', `the shot:\n${SPACED}\nlooks right`],
    ['a line of its own, with Japanese and full-width blanks', FULL_WIDTH],
    ['a line of its own in backticks, with Japanese and full-width blanks', `\`${FULL_WIDTH}\``],
  ])('draws %s', async (_name, text) => {
    const wanted = text.includes('写し') ? FULL_WIDTH : SPACED
    const { container, fake } = await drawnPaths(text, 1)
    expect(fake.asked).toEqual([wanted])
    expect(alts(container)).toEqual([wanted.split('/').pop()])
  })

  it('opens the file preview with the whole path when tapped', async () => {
    const onOpenFile = vi.fn()
    const { container } = await drawnPaths(SPACED, 1, { onOpenFile })
    fireEvent.click(container.querySelector('img.md-image'))
    expect(onOpenFile).toHaveBeenCalledWith(SPACED)
  })

  it.each([
    ['in a sentence', `see ${SPACED} for it`],
    ['in backticks in a sentence', `see \`${SPACED}\` for it`],
    ['after text on its line', `the shot ${SPACED}`],
  ])('does not draw it %s', (_name, text) => {
    anyImage()
    const { container } = render(<MessageRenderer text={text} onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
  })

  it('does not draw a written ![](…) whose destination holds a blank, as markdown reads it', () => {
    anyImage()
    const { container } = render(<MessageRenderer text={`![a](${SPACED})`} onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
  })

  it('still reads two paths on one line as two, and a path without blanks as before', async () => {
    const { container, fake } = await drawnPaths('~/out/a.png ~/out/b.png', 2)
    expect(fake.asked.sort()).toEqual(['~/out/a.png', '~/out/b.png'])
    expect(alts(container).sort()).toEqual(['a.png', 'b.png'])
  })
})

describe('the path of a picture in the scratchpad the harness gives a session', () => {
  // macOS spells /tmp with /private in front, which is what the backend sees after it resolves the link
  const PRIVATE = '/private'
  const PAD = `${PRIVATE}/tmp/claude-501/s/1a2b3c4d5e6f/scratchpad`

  it.each([
    ['a line of its own', `${PAD}/shot.png`],
    ['a line of its own in backticks', `\`${PAD}/shot.png\``],
    ['a line of its own among other lines', `the shot:\n${PAD}/shot.png\nlooks right`],
    ['a line of its own, spelled from /tmp', '/tmp/claude-501/s/1a2b3c4d5e6f/scratchpad/shot.png'],
    ['a line of its own, in a folder below the scratchpad', `${PAD}/out/two words/shot.png`],
  ])('draws %s, read through the image endpoint', async (_name, text) => {
    const wanted = text.replaceAll('`', '').split('\n').find((line) => line.includes('scratchpad'))
    const { container, fake } = await drawnPaths(text, 1)
    expect(fake.asked).toEqual([wanted])
    expect(alts(container)).toEqual([wanted.split('/').pop()])
  })

  it('draws the path inside a sentence under it and leaves the link', async () => {
    const { container, fake, links } = await drawnPaths(`I put it in ${PAD}/shot.png for you`, 1)
    expect(fake.asked).toEqual([`${PAD}/shot.png`])
    expect(alts(container)).toEqual(['shot.png'])
    expect(links).toEqual([`${PAD}/shot.png`])
  })

  it('links a path in backticks and one with a capital extension inside a sentence, and draws both', async () => {
    const { container, links } = await drawnPaths(`the first is \`${PAD}/a.png\` and the second ${PAD}/b.JPG now`, 2)
    expect(links).toEqual([`${PAD}/a.png`, `${PAD}/b.JPG`])
    expect(alts(container)).toEqual(['a.png', 'b.JPG'])
  })

  it('opens the file preview with the whole path when tapped', async () => {
    const onOpenFile = vi.fn()
    const { container } = await drawnPaths(`${PAD}/shot.png`, 1, { onOpenFile })
    fireEvent.click(container.querySelector('img.md-image'))
    expect(onOpenFile).toHaveBeenCalledWith(`${PAD}/shot.png`)
  })

  it.each([
    ['a picture in /tmp outside the scratchpad', '/tmp/x.png'],
    ['a picture in the scratchpad folder of the user, not below scratchpad', `${PRIVATE}/tmp/claude-501/s/1a2b3c4d5e6f/x.png`],
    ['a scratchpad path with a session name that is not letters and digits', `${PRIVATE}/tmp/claude-501/s/a-b/scratchpad/x.png`],
    ['an svg in the scratchpad', `${PAD}/logo.svg`],
    ['a text file in the scratchpad', `${PAD}/note.txt`],
    ['a longer name than the extension in the scratchpad', `${PAD}/a.png.bak`],
  ])('draws no image from %s', (_name, path) => {
    anyImage()
    const { container } = render(<MessageRenderer text={`${path}\n\nsee ${path} for it`} onOpenFile={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
  })
})
