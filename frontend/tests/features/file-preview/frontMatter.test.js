// md の先頭の frontmatter を本文から切り離す判定の場合わけ。
import { it, expect } from 'vitest'
import { splitFrontMatter } from '../../../src/features/file-preview/frontMatter.js'

it('leaves a text without a frontmatter as the body', () => {
  const text = '# Title\n\n---\n\nbody\n'
  expect(splitFrontMatter(text)).toEqual({ fields: null, raw: null, body: text })
})

it('is no frontmatter when the opening line is not exactly the fence', () => {
  for (const text of ['--- \ntitle: a\n---\nbody', ' ---\ntitle: a\n---\nbody', '----\ntitle: a\n---\nbody']) {
    expect(splitFrontMatter(text).raw).toBeNull()
  }
})

it('is no frontmatter without a closing fence', () => {
  const text = '---\ntitle: a\n\nbody without a close\n'
  expect(splitFrontMatter(text)).toEqual({ fields: null, raw: null, body: text })
})

it('splits the keys, the raw text and the body, closed by a fence or by three dots', () => {
  const fenced = splitFrontMatter('---\ntitle: Hello\nstatus: draft\n---\n# Body\n')
  expect(fenced.fields).toEqual([{ key: 'title', value: 'Hello' }, { key: 'status', value: 'draft' }])
  expect(fenced.raw).toBe('title: Hello\nstatus: draft')
  expect(fenced.body).toBe('# Body\n')
  expect(splitFrontMatter('---\ntitle: a\n...\nbody').body).toBe('body')
})

it('accepts \\r\\n line breaks', () => {
  const result = splitFrontMatter('---\r\ntitle: Hello\r\nowner: me\r\n---\r\nbody\r\n')
  expect(result.fields).toEqual([{ key: 'title', value: 'Hello' }, { key: 'owner', value: 'me' }])
  expect(result.raw).toBe('title: Hello\r\nowner: me')
  expect(result.body).toBe('body\r\n')
})

it('takes the enclosing quotes off a value and keeps the colons inside it', () => {
  const result = splitFrontMatter('---\na: "x: y"\nb: \'z\'\nc:   spaced  \nd: "open\nurl: http://e.com\n---\n')
  expect(result.fields).toEqual([
    { key: 'a', value: 'x: y' },
    { key: 'b', value: 'z' },
    { key: 'c', value: 'spaced' },
    { key: 'd', value: '"open' },
    { key: 'url', value: 'http://e.com' },
  ])
})

it('adds indented lines and list lines to the value of the key before them', () => {
  const result = splitFrontMatter('---\ntags:\n  - a\n  - b\nkind: x\nlist:\n- p\n- q\nnested:\n  inner: 1\n    deeper: 2\n---\n')
  expect(result.fields).toEqual([
    { key: 'tags', value: '  - a\n  - b' },
    { key: 'kind', value: 'x' },
    { key: 'list', value: '- p\n- q' },
    { key: 'nested', value: '  inner: 1\n    deeper: 2' },
  ])
})

it('cannot be a table when a line without indent is not a key, but keeps the raw text', () => {
  for (const raw of ['title: a\njust text', '- orphan\ntitle: a', '# comment\ntitle: a', 'url://x']) {
    const result = splitFrontMatter(`---\n${raw}\n---\nbody`)
    expect(result.fields).toBeNull()
    expect(result.raw).toBe(raw)
    expect(result.body).toBe('body')
  }
})

it('reads an empty frontmatter as no field', () => {
  expect(splitFrontMatter('---\n---\nbody')).toEqual({ fields: [], raw: '', body: 'body' })
})
