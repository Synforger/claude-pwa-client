/** Lines counted from 1, as the editor's own range counted from 0. */
import * as vscode from 'vscode';
import type { LineRange } from '../place/place';

export function lineRange({ start, end }: LineRange): vscode.Range {
  return new vscode.Range(start - 1, 0, end - 1, 0);
}
