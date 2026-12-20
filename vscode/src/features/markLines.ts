/** The hands `mark` and `clear`: colour lines of a file in the editor, and take the colours off a file. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';
import { fileOf, linesOf } from './handFields';
import { MARK_COLORS, Marks } from './marks';

export function markLines(host: FeatureHost): Feature {
  const marks = new Marks();
  host.subscribe(marks, vscode.window.onDidChangeVisibleTextEditors((editors) => marks.paint(editors)));
  return {
    actions: {
      mark: (args: HandArgs) => {
        const file = fileOf(args);
        const lines = linesOf(args);
        if (file && lines) {
          marks.add(file, lines, MARK_COLORS.find((known) => known === args.color) ?? 'info');
        }
      },
      clear: (args: HandArgs) => {
        const file = fileOf(args);
        if (file) {
          marks.clear(file);
        }
      },
    },
  };
}
