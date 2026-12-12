import { expect, test } from 'vitest';
import { wholeLines } from '../../src/features/lineRange';

const document = (lengths: number[]) => ({
  lineCount: lengths.length,
  lineAt: (line: number) => ({ range: { end: { character: lengths[line]! } } }),
});

test('whole lines run from the start of the first line to the end of the last, lines counted from 1', () => {
  expect(wholeLines(document([5, 8, 3, 9]), 2, 3)).toMatchObject({
    startLine: 1,
    startCharacter: 0,
    endLine: 2,
    endCharacter: 3,
  });
});

test('an end past the last line is the last line', () => {
  expect(wholeLines(document([5, 8]), 1, 99)).toMatchObject({ endLine: 1, endCharacter: 8 });
});
