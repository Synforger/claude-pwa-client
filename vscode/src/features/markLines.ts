/** The hands `mark` and `clear`: colour lines of a file in the editor, and take the colours off a file. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandData } from './feature';
import { fileOf, linesOf } from './handFields';
import { MARK_COLORS, Marks } from './marks';

export function markLines(host: FeatureHost): Feature {
  const marks = new Marks();
  host.subscribe(marks, vscode.window.onDidChangeVisibleTextEditors((editors) => marks.paint(editors)));
  return {
    actions: {
      mark: (hand: HandData) => {
        const file = fileOf(hand);
        const lines = linesOf(hand);
        if (file && lines) {
          marks.add(file, lines, MARK_COLORS.find((known) => known === hand.color) ?? 'info');
        }
      },
      clear: (hand: HandData) => {
        const file = fileOf(hand);
        if (file) {
          marks.clear(file);
        }
      },
    },
  };
}
