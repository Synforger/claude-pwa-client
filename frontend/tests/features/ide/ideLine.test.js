import { describe, it, expect } from 'vitest'

import { hideIdeLine } from '../../../src/features/ide/ideLine.js'
import { reconcileUserMessage } from '../../../src/features/chat/reconcileUserMessage.js'

describe('the line a message from VS Code carries', () => {
  it('is taken off the end, with a selection or with the lines in view', () => {
    expect(hideIdeLine('ここは何? [VS Code proj: ~/proj/a.py:3-9 選択中]')).toBe('ここは何?')
    expect(hideIdeLine('ここは何? [VS Code proj: ~/proj/a.py 見ている行 1-40]')).toBe('ここは何?')
    expect(hideIdeLine('一行目\n二行目 [VS Code my app: ~/app/[id]/page.tsx:1-2 選択中]')).toBe('一行目\n二行目')
    expect(hideIdeLine('[voice] 読んで [VS Code proj: ~/proj/a.py:3-3 選択中]')).toBe('[voice] 読んで')
  })

  it('is taken off the end also with a preview in front or with no file known', () => {
    expect(hideIdeLine('これ読んで [VS Code proj: ~/proj/README.md プレビュー]')).toBe('これ読んで')
    expect(hideIdeLine('これ読んで [VS Code proj]')).toBe('これ読んで')
    expect(hideIdeLine('一行目\n二行目 [VS Code my app]')).toBe('一行目\n二行目')
    expect(hideIdeLine('[voice] 読んで [VS Code proj]')).toBe('[voice] 読んで')
    expect(hideIdeLine('読んで [VS Code proj: ~/app/[id]/page.md プレビュー]')).toBe('読んで')
  })

  it('leaves what was typed', () => {
    expect(hideIdeLine('設定は [VS Code の欄] にある')).toBe('設定は [VS Code の欄] にある')
    expect(hideIdeLine('見出しは [VS Code proj: メモ]')).toBe('見出しは [VS Code proj: メモ]')
    expect(hideIdeLine('[VS Code x] を直して [VS Code proj: ~/a.py:1-1 選択中]')).toBe('[VS Code x] を直して')
    expect(hideIdeLine('[VS Code] を直して')).toBe('[VS Code] を直して')
    expect(hideIdeLine('見出しは [VS Code proj: プレビュー を見て]')).toBe('見出しは [VS Code proj: プレビュー を見て]')
    expect(hideIdeLine(undefined)).toBe(undefined)
  })

  it('does not make the record a second bubble when the text is all that ties it to the one sent', () => {
    const sent = [{ id: 'b1', role: 'user', text: 'ここは何?', createdAt: 1000 }]
    const next = reconcileUserMessage(sent, 'ここは何? [VS Code proj: ~/proj/a.py:3-9 選択中]', 'u1', null, 2000)
    expect(next).toHaveLength(1)
    expect(next[0]).toMatchObject({ id: 'b1', uuid: 'u1' })
    for (const line of ['[VS Code proj]', '[VS Code proj: ~/proj/a.md プレビュー]']) {
      expect(reconcileUserMessage(sent, `ここは何? ${line}`, 'u2', null, 2000)).toHaveLength(1)
    }
  })
})
