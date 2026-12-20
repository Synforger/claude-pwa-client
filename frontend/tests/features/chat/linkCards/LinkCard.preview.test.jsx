// @vitest-environment jsdom
//
// The link cards lie in one row, and a card that comes into view asks the backend once for the title and the picture
// of its page: the picture shows without a Referer, and a page that gives none, or a picture that cannot be loaded,
// leaves the card with no frame for it.
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'
import MessageItem from '../../../../src/features/chat/MessageItem.jsx'

let watched // element → the callback that says it is seen
let pages // url → the answer of the backend
let asked // the URLs the backend was asked about
let doors // the doors of the backend that were asked

class Observer {
  constructor(callback) { this.callback = callback; this.elements = [] }
  observe(element) { this.elements.push(element); watched.set(element, this.callback) }
  disconnect() { for (const element of this.elements) watched.delete(element) }
}

beforeEach(() => {
  watched = new Map()
  pages = {}
  asked = []
  doors = new Set()
  vi.stubGlobal('IntersectionObserver', Observer)
  vi.stubGlobal('fetch', vi.fn(async (path, options) => {
    const { url } = JSON.parse(options.body)
    asked.push(url)
    doors.add(`${options.method} ${new URL(path, 'http://screen.invalid').pathname}`)
    if (!pages[url]) return new Response('{}', { status: 500 })
    return new Response(JSON.stringify(pages[url]), { status: 200 })
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const show = (text) => render(<MessageItem msg={{ id: 'a1', role: 'agent', text }} onOpenFile={() => {}} onFork={null} />)
const cards = (container) => [...container.querySelectorAll('.link-cards-row > .link-card')]
const see = (...elements) => act(async () => {
  for (const element of elements) watched.get(element)?.([{ isIntersecting: true, target: element }])
  await new Promise((done) => setTimeout(done, 0))
})
const written = (card) => ({
  image: card.querySelector('img')?.getAttribute('src') ?? null,
  title: card.querySelector('.link-card-title')?.textContent ?? null,
  domain: card.querySelector('.link-card-domain').textContent,
})

describe('what a seen link card adds', () => {
  it('lies in one row, and asks only about the cards that are seen', async () => {
    const urls = [1, 2, 3].map((n) => `https://seen.example.com/${n}`)
    pages[urls[0]] = { title: 'The first page', image: 'https://pictures.example.com/1.png' }
    const { container } = show(urls.map((url) => `- ${url}`).join('\n'))
    expect(cards(container)).toHaveLength(3)
    expect(container.querySelectorAll('.link-cards-row')).toHaveLength(1)
    expect(asked).toEqual([])

    await see(cards(container)[0])
    expect(asked).toEqual([urls[0]])
    expect([...doors]).toEqual(['POST /link-preview'])
    expect(cards(container).map(written)).toEqual([
      { image: 'https://pictures.example.com/1.png', title: 'The first page', domain: 'seen.example.com' },
      { image: null, title: '/2', domain: 'seen.example.com' },
      { image: null, title: '/3', domain: 'seen.example.com' },
    ])
    const picture = cards(container)[0].querySelector('img')
    expect(picture.getAttribute('referrerpolicy')).toBe('no-referrer')
    expect(cards(container)[0].firstElementChild).toBe(picture)
  })

  it('takes the title of the page, else the text of the link, and shows no frame without a picture', async () => {
    pages['https://titles.example.com/named'] = { title: 'Named by its page', image: null }
    pages['https://titles.example.com/unnamed'] = { title: null, image: null }
    const { container } = show('[first](https://titles.example.com/named) [second](https://titles.example.com/unnamed) '
      + '[third](https://titles.example.com/failed)')
    await see(...cards(container))
    expect(cards(container).map(written)).toEqual([
      { image: null, title: 'Named by its page', domain: 'titles.example.com' },
      { image: null, title: 'second', domain: 'titles.example.com' },
      { image: null, title: 'third', domain: 'titles.example.com' },
    ])
    expect(container.querySelector('.link-cards img')).toBeNull()
  })

  it('asks about one address once, for two replies and after a reply is drawn again', async () => {
    const url = 'https://once.example.com/page'
    pages[url] = { title: 'Once', image: 'https://once.example.com/p.png' }
    const first = show(url)
    const second = show(`again ${url}`)
    await see(...cards(first.container), ...cards(second.container))
    expect(cards(second.container).map(written)[0].title).toBe('Once')
    cleanup()
    // drawn again, the card has its answer from the start
    const { container } = show(url)
    expect(written(cards(container)[0])).toEqual({ image: pages[url].image, title: 'Once', domain: 'once.example.com' })
    expect(watched.size).toBe(0)
    expect(asked).toEqual([url])
  })

  it('does not ask again about an address that failed', async () => {
    const url = 'https://failing.example.com/page'
    const { container } = show(url)
    await see(...cards(container))
    cleanup()
    const again = show(url)
    await see(...cards(again.container))
    expect(asked).toEqual([url])
    expect(written(cards(again.container)[0])).toEqual({ image: null, title: '/page', domain: 'failing.example.com' })
  })

  it('removes the frame of a picture that cannot be loaded, and keeps it removed', async () => {
    const url = 'https://broken.example.com/page'
    pages[url] = { title: 'Broken picture', image: 'https://broken.example.com/gone.png' }
    const { container } = show(url)
    await see(...cards(container))
    fireEvent.error(container.querySelector('.link-card img'))
    expect(written(cards(container)[0])).toEqual({ image: null, title: 'Broken picture', domain: 'broken.example.com' })
    cleanup()
    expect(show(url).container.querySelector('.link-card img')).toBeNull()
  })
})
