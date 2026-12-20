// @vitest-environment jsdom
//
// `$…$` and `$$…$$` in an agent's reply are drawn as formulas. A dollar sign of a shell variable or of an amount of
// money is never read as math: such a text shows exactly as it did.
import { describe, it, expect, afterEach } from 'vitest'
import { render, cleanup, waitFor, act } from '@testing-library/react'
import MessageItem from '../../../../src/features/chat/MessageItem.jsx'
import MessageRenderer from '../../../../src/features/chat/MessageRenderer.jsx'

afterEach(cleanup)

const show = (text, extra = {}, props = {}) => render(
  <MessageItem msg={{ id: 'a', role: 'agent', text, ...extra }} onOpenFile={() => {}} onFork={null} {...props} />).container
const settle = () => act(() => new Promise((resolve) => { setTimeout(resolve, 20) }))
const formulas = (container) => [...container.querySelectorAll('.math-tex')]
// the TeX a formula was drawn from, as KaTeX keeps it
const texOf = (formula) => formula.querySelector('annotation').textContent
const drawn = async (container, count) => {
  await waitFor(() => expect(formulas(container)).toHaveLength(count), { timeout: 5_000 })
  return formulas(container)
}

describe('math in a reply', () => {
  it('draws inline math and display math', async () => {
    const container = show('面積は $\\pi r^2$ です。$a_1$ と $b_{2}$、$x*y$ と $z*w$。\n\n$$ E = mc^2 $$')
    const all = await drawn(container, 6)
    expect(all.map(texOf)).toEqual(['\\pi r^2', 'a_1', 'b_{2}', 'x*y', 'z*w', 'E = mc^2'])
    expect(all.map((f) => f.classList.contains('display'))).toEqual([false, false, false, false, false, true])
    expect(container.querySelector('em')).toBeNull()
    expect(container.textContent).toContain('面積は')
  })

  it('draws a block between two lines of $$, whatever its lines begin with', async () => {
    const container = show('和は次です。\n\n$$\n\\begin{aligned}\ns &= a \\\\\n  &\\quad\n+ b\n- c\n\\end{aligned}\n$$\n\nおわり。')
    const [formula] = await drawn(container, 1)
    expect(formula.classList.contains('display')).toBe(true)
    expect(texOf(formula)).toContain('+ b\n- c')
    expect(container.querySelector('ul')).toBeNull()
  })

  it('draws a pair after a shell variable or an escaped dollar', async () => {
    const container = show('$HOME に置く。式は $x+1$ です。\\$$y$')
    expect((await drawn(container, 2)).map(texOf)).toEqual(['x+1', 'y'])
    expect(container.textContent).toContain('$HOME に置く')
  })

  it.each([
    'cd $HOME and run it',
    '${PWA_SID} と ${PWA_NOTE} を読みます',
    'echo $PATH',
    '$5 と $10 のどちらか',
    '$5と$10',
    'US$5 か $10,$20 です',
    '価格は$100です。$200もあります',
    'cp $HOME/$USER/a $TMPDIR/$NAME',
    'PATH=$PATH:$HOME/bin:${EXTRA}',
    '$A=$B のとき $(date) と $(pwd) を使う',
    '$HOME の下の $ の記号',
    '値は $NAME$ と書く',
    'PID は $$ で、親は $PPID と $$ です',
    'echo $$; kill $$ now',
    'run `$x$` and `echo $HOME` then $ ls',
    '$a `code` b$ のまま',
    '\\$x\\$ は記号',
    '$ npm test\n$ npm run build',
    '```\n$x$\n$$\ny\n$$\n```',
    '    $$\n    indented\n    $$',
    '[$HOME](https://example.com/$x) と https://example.com/a?b=$c$',
    '| $HOME | $5 |\n|---|---|\n| $PATH | $10 |',
    '$**bold** words $ stay',
  ])('shows %j as it did', async (text) => {
    // the same text drawn without math (the control: an agent's reply before this)
    const before = render(<MessageRenderer text={text} onOpenFile={() => {}} />).container.innerHTML
    cleanup()
    const container = render(<MessageRenderer text={text} onOpenFile={() => {}} math />).container
    await settle()
    expect(formulas(container)).toEqual([])
    expect(container.innerHTML).toBe(before)
  })

  it('shows the source of a formula that cannot be drawn', async () => {
    const container = show('good $x$ and bad $\\nosuchcommand{y}$')
    await drawn(container, 1)
    expect(container.textContent).toContain('$\\nosuchcommand{y}$')
  })

  it('makes no link or element out of what a formula asks for', async () => {
    const container = show('$\\href{javascript:alert(1)}{x}$ and $y$')
    await drawn(container, 2)
    expect(container.querySelector('a, [href]')).toBeNull()
  })

  it('draws no math in a message of the user or in a reply still arriving', async () => {
    const mine = render(<MessageItem msg={{ id: 'u', role: 'user', text: '$x+1$' }} onOpenFile={() => {}} onFork={null} />).container
    const arriving = show('$x+2$', { streaming: true }, { isLast: true })
    const finished = show('$x+3$')
    await drawn(finished, 1)
    expect(formulas(mine)).toEqual([])
    expect(formulas(arriving)).toEqual([])
    expect(mine.textContent).toContain('$x+1$')
  })
})
