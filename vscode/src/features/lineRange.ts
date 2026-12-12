/** Lines counted from 1, as the editor's own ranges counted from 0. */
import * as vscode from 'vscode';
import type { LineRange } from '../place/place';

/** From the start of the first line to the start of the last: the range that marks and reveals lines. */
export function lineRange({ start, end }: LineRange): vscode.Range {
  return new vscode.Range(start - 1, 0, end - 1, 0);
}

/** The lines `start` to `end` of a document whole, to the end of the last: the range a hand that reads or places
 * something across lines means. `end` past the last line is the last line. */
export function wholeLines(
  document: { lineCount: number; lineAt: (line: number) => { range: { end: { character: number } } } },
  start: number,
  end: number,
): vscode.Range {
  const last = Math.min(end, document.lineCount) - 1;
  return new vscode.Range(start - 1, 0, last, document.lineAt(last).range.end.character);
}
