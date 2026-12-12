import { expect, test } from 'vitest';
import { MAX_SYMBOLS, placesOf, problemsOf, symbolsOf } from '../../src/features/languageAnswers';

const at = (line: number) => ({ line });
const range = (start: number, end = start) => ({ start: at(start), end: at(end) });
const file = (fsPath: string) => ({ scheme: 'file', fsPath });

test('a link is placed by where it leads: its selection, else its whole range', () => {
  const { places } = placesOf([
    { targetUri: file('/a'), targetRange: range(0, 9), targetSelectionRange: range(2) },
    { targetUri: file('/b'), targetRange: range(4, 6) },
  ]);

  expect(places).toEqual([
    { file: '/a', start: 3, end: 3 },
    { file: '/b', start: 5, end: 7 },
  ]);
});

test.each([
  [0, 'error'],
  [1, 'warning'],
  [2, 'info'],
  [3, 'hint'],
  [9, 'info'],
])('the severity number %i is read as the word %s', (severity, word) => {
  expect(problemsOf([{ range: range(0), severity, message: 'm' }])[0]!.severity).toBe(word);
});

test('a flat list of symbols names the parent by its container, an empty container is none', () => {
  const symbols = symbolsOf(
    [
      { name: 'open', kind: 5, location: { range: range(1) }, containerName: 'Box' },
      { name: 'run', kind: 11, location: { range: range(3) }, containerName: '' },
    ],
    (kind) => `kind${kind}`,
  );

  expect(symbols.map(({ name, parent, kind }) => [name, parent, kind])).toEqual([
    ['open', 'Box', 'kind5'],
    ['run', null, 'kind11'],
  ]);
});

test('symbols stop at the cap, also inside a tree', () => {
  const tree = [{ name: 'top', kind: 4, range: range(0), children: Array.from({ length: MAX_SYMBOLS + 5 }, (_, n) => ({ name: `m${n}`, kind: 5, range: range(n) })) }];

  expect(symbolsOf(tree, String)).toHaveLength(MAX_SYMBOLS);
});

test('a message is cut by characters, so that a letter outside the basic plane is never split', () => {
  const [problem] = problemsOf([{ range: range(0), severity: 0, message: '😀'.repeat(400) }]);

  expect([...problem!.message]).toHaveLength(300);
  expect(problem!.message.endsWith('😀')).toBe(true);
});
