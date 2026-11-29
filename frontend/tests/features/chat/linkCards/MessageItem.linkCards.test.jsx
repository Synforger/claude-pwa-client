// @vitest-environment jsdom
//
// The web links of an agent's reply show as cards under its bubble, written with the text of the link and its domain
// until a card is seen (what a seen card adds is in LinkCard.preview.test.jsx).
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent } from '@testing-library/react'
import MessageItem from '../../../../src/features/chat/MessageItem.jsx'
import { AGENT_MESSAGE_OPENING } from '../../../../src/features/chat/agentMessage.js'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  delete window.navigator.standalone
})

const reply = (text, extra = {}) => ({ id: 'a1', role: 'agent', text, ...extra })
const show = (msg, props = {}) => render(<MessageItem msg={msg} onOpenFile={() => {}} onFork={null} {...props} />)
const cards = (container) => [...container.querySelectorAll('.link-card')].map((card) => ({
  href: card.getAttribute('href'),
  title: card.querySelector('.link-card-title')?.textContent ?? null,
  domain: card.querySelector('.link-card-domain').textContent,
}))

describe('the link cards under a reply', () => {
  it('shows the text of a link, or the path of a bare address, with the domain', () => {
    const text = [
      'read [the guide](https://docs.example.com/guide) and https://example.org/a%20page/two?x=1',
      'the top: https://example.net/ and www.example.edu/news',
      'by name [the reference][ref]\n\n[ref]: http://ref.example.com/r',
    ].join('\n\n')
    const { container } = show(reply(text))
    expect(cards(container)).toEqual([
      { href: 'https://docs.example.com/guide', title: 'the guide', domain: 'docs.example.com' },
      { href: 'https://example.org/a%20page/two?x=1', title: '/a page/two', domain: 'example.org' },
      { href: 'https://example.net/', title: null, domain: 'example.net' },
      { href: 'http://www.example.edu/news', title: '/news', domain: 'www.example.edu' },
      { href: 'http://ref.example.com/r', title: 'the reference', domain: 'ref.example.com' },
    ])
    // the cards sit outside the bubble, right under it
    const list = container.querySelector('.link-cards')
    expect(list.previousElementSibling.className).toBe('bubble')
  })

  it('shows one card for an address written twice, with the text it was given', () => {
    const { container } = show(reply('https://example.com and again [home](https://example.com/)'))
    expect(cards(container)).toEqual([{ href: 'https://example.com/', title: 'home', domain: 'example.com' }])
  })

  it('shows five cards and one line for the rest', () => {
    const text = Array.from({ length: 7 }, (_, i) => `- https://example.com/${i}`).join('\n')
    const { container } = show(reply(`${text}\n- https://example.com/0`))
    expect(cards(container).map((card) => card.title)).toEqual(['/0', '/1', '/2', '/3', '/4'])
    expect(container.querySelector('.link-cards-more').textContent).toBe('2 more')
  })

  it('has no line for the rest at five', () => {
    const text = Array.from({ length: 5 }, (_, i) => `- https://example.com/${i}`).join('\n')
    const { container } = show(reply(text))
    expect(cards(container)).toHaveLength(5)
    expect(container.querySelector('.link-cards-more')).toBeNull()
  })

  it.each([
    ['this machine', 'http://localhost:5173/x and http://127.0.0.1:8775/page.html'],
    ['the tailnet', 'https://mac.tail1234.ts.net/page and [it](https://mac.tail1234.ts.net.:8443/)'],
    ['a picture', 'https://example.com/a.PNG and [shot](https://example.com/b.jpg?w=2) ![c](https://example.com/c)'],
    ['code', '`https://example.com/inline`\n\n```\nhttps://example.com/block\n```'],
    ['something that is not a web page', '[mail](mailto:a@example.com) [app](slack://open) [near](docs/a.md) ~/a.md'],
  ])('shows none for links to %s, which stay as they are in the text', (_name, text) => {
    // only the web page beside them gets a card (the others were read and left out)
    const { container } = show(reply(`${text}\n\n[the page](https://example.com/kept)`))
    expect(cards(container).map((card) => card.title)).toEqual(['the page'])
  })

  it('shows none under a message of the user, a message from another tab, or a reply still arriving', () => {
    const text = 'see https://example.com/page'
    const relayed = `${AGENT_MESSAGE_OPENING}\n<agent-message from="tools" session="ses_sender">\n${text}\n</agent-message>`
    const without = [
      show({ id: 'u1', role: 'user', text }),
      show({ id: 'u2', role: 'user', text: relayed }),
      show(reply(text, { streaming: true }), { isLast: true }),
    ]
    for (const { container } of without) expect(container.querySelector('.link-cards')).toBeNull()
    expect(cards(show(reply(text)).container)).toHaveLength(1)
  })

  it('puts the cards between the reply and its tool lines', () => {
    const tools = [{ id: 't1', name: 'Bash', label: 'ls', shortLabel: 'ls' }]
    const { container } = show(reply('https://example.com/tools', { tools }))
    expect([...container.querySelector('.agent-block').children].slice(0, 3).map((el) => el.className))
      .toEqual(['bubble', 'link-cards', 'tool-log'])
  })

  it('asks nothing of anyone for a card that has not been seen', () => {
    const fetched = vi.fn()
    vi.stubGlobal('fetch', fetched)
    vi.stubGlobal('IntersectionObserver', class { observe() {} disconnect() {} })
    const { container } = show(reply('https://example.com/quiet'))
    expect(cards(container)).toHaveLength(1)
    expect(fetched).not.toHaveBeenCalled()
    expect(container.querySelector('.link-cards img, .link-cards iframe, .link-cards link')).toBeNull()
  })

  it('opens a card the way the link in the text opens', () => {
    const { container } = show(reply('https://example.com/open'))
    const [inText, card] = container.querySelectorAll('a')
    for (const name of ['href', 'target', 'rel']) expect(card.getAttribute(name)).toBe(inText.getAttribute(name))
    expect(card.getAttribute('target')).toBe('_blank')
  })

  it('hands a card to Safari from the home screen web app', () => {
    window.navigator.standalone = true
    const location = { href: 'https://screen.invalid/', hostname: 'screen.invalid', protocol: 'https:' }
    const opened = []
    const real = Object.getOwnPropertyDescriptor(window, 'location')
    Object.defineProperty(window, 'location', {
      configurable: true,
      value: { ...location, get href() { return location.href }, set href(url) { opened.push(url) } },
    })
    try {
      const { container } = show(reply('https://example.com/safari'))
      expect(fireEvent.click(container.querySelector('.link-card'))).toBe(false)
      expect(opened).toEqual(['x-safari-https://example.com/safari'])
    } finally {
      Object.defineProperty(window, 'location', real)
    }
  })
})
