import { expect, test } from 'vitest';
import { replyMark } from '../../src/features/noteReplyMark';

test('the mark holds the name of the file, not its path, and the line', () => {
  expect(replyMark('/work/app/src/a.py', 12)).toBe('[VS Code 注釈 a.py:12 への返事]');
  expect(replyMark('C:\\work\\a.py', 3)).toBe('[VS Code 注釈 a.py:3 への返事]');
});

test('brackets, newlines and other controls are taken out of the name, so the mark cannot be closed or broken', () => {
  expect(replyMark('/w/a]b[c\nd\te\u2028f.py', 1)).toBe('[VS Code 注釈 abcdef.py:1 への返事]');
});

test('the name is cut to 40 characters after the cleaning, by whole characters', () => {
  const long = `${'あ'.repeat(30)}[${'い'.repeat(30)}`;
  expect(replyMark(`/w/${long}`, 2)).toBe(`[VS Code 注釈 ${'あ'.repeat(30)}${'い'.repeat(10)}:2 への返事]`);
  expect(replyMark(`/w/${'😀'.repeat(50)}`, 2)).toBe(`[VS Code 注釈 ${'😀'.repeat(40)}:2 への返事]`);
});
