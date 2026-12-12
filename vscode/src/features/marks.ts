/** The lines tabs have coloured in this window, painted again whenever their file comes back on screen. */
import * as vscode from 'vscode';
import type { LineRange } from '../place/place';
import { lineRange } from './lineRange';

export type MarkColor = 'info' | 'warn' | 'ok';

export const MARK_COLORS: readonly MarkColor[] = ['info', 'warn', 'ok'];

/** Translucent, so that the code stays readable on a light and on a dark theme. */
const BACKGROUNDS: Record<MarkColor, string> = {
  info: 'rgba(56, 139, 253, 0.22)',
  warn: 'rgba(219, 154, 4, 0.28)',
  ok: 'rgba(46, 160, 67, 0.22)',
};

export class Marks {
  private readonly styles = new Map<MarkColor, vscode.TextEditorDecorationType>(
    MARK_COLORS.map((color) => [
      color,
      vscode.window.createTextEditorDecorationType({
        isWholeLine: true,
        backgroundColor: BACKGROUNDS[color],
        overviewRulerColor: BACKGROUNDS[color],
        overviewRulerLane: vscode.OverviewRulerLane.Full,
      }),
    ]),
  );

  /** Marked lines of each file, by its path. */
  private readonly marked = new Map<string, { lines: LineRange; color: MarkColor }[]>();

  add(file: string, lines: LineRange, color: MarkColor): void {
    const path = vscode.Uri.file(file).fsPath;
    this.marked.set(path, [...(this.marked.get(path) ?? []), { lines, color }]);
    this.paint(vscode.window.visibleTextEditors);
  }

  /** Take every mark off one file. */
  clear(file: string): void {
    this.marked.delete(vscode.Uri.file(file).fsPath);
    this.paint(vscode.window.visibleTextEditors);
  }

  paint(editors: readonly vscode.TextEditor[]): void {
    for (const editor of editors) {
      if (editor.document.uri.scheme !== 'file') {
        continue;
      }
      const marks = this.marked.get(editor.document.uri.fsPath) ?? [];
      for (const [color, style] of this.styles) {
        editor.setDecorations(
          style,
          marks.filter((mark) => mark.color === color).map((mark) => lineRange(mark.lines)),
        );
      }
    }
  }

  dispose(): void {
    for (const style of this.styles.values()) {
      style.dispose();
    }
  }
}
