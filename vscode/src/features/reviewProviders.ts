/** The three providers that show the notes of `ReviewNotes`: a lens above a line, a hint inside a line and a hover over lines. Made by `reviewMarks.ts`. */
import * as vscode from 'vscode';
import { wholeLines } from './lineRange';
import type { ReviewNotes } from './reviewNotes';

/** `![alt](address)` and `![alt][name]`: the picture's notation is left out of a text, not shown as text. */
const IMAGE_MARKUP = /!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])/g;

/** The command a lens carries: it does nothing, because a lens with no command is not always drawn. */
export const LENS_COMMAND = 'claudePwaClient.lensNoop';

/** A lens above each line a tab put one on. */
export function lensProvider(notes: ReviewNotes, changed: vscode.Event<void>): vscode.CodeLensProvider {
  return {
    onDidChangeCodeLenses: changed,
    provideCodeLenses: (document) =>
      notes.lensesOf(document.uri.fsPath).map(
        (note) =>
          new vscode.CodeLens(new vscode.Range(note.line - 1, 0, note.line - 1, 0), {
            title: note.text,
            command: LENS_COMMAND,
          }),
      ),
  };
}

/** A hint at each position a tab put one on, as far as the lines the editor asks for. */
export function hintProvider(notes: ReviewNotes, changed: vscode.Event<void>): vscode.InlayHintsProvider {
  return {
    onDidChangeInlayHints: changed,
    provideInlayHints: (document, range) =>
      notes
        .hintsOf(document.uri.fsPath)
        .filter((note) => note.line - 1 >= range.start.line && note.line - 1 <= range.end.line)
        .map((note) => new vscode.InlayHint(new vscode.Position(note.line - 1, note.column - 1), note.text)),
  };
}

/** The texts of every hover whose lines hold the position, in one hover. */
export function hoverProvider(notes: ReviewNotes): vscode.HoverProvider {
  return {
    provideHover: (document, position) => {
      const line = position.line + 1;
      const found = notes.hoversOf(document.uri.fsPath).filter((note) => note.start <= line && line <= note.end);
      const first = found[0];
      if (!first) {
        return undefined;
      }
      return new vscode.Hover(found.map((note) => plainText(note.text)), wholeLines(document, first.start, first.end));
    },
  };
}

/** A text as text: the editor reads no markup, no link and no HTML in it, and no picture is fetched for it. */
function plainText(text: string): vscode.MarkdownString {
  const shown = new vscode.MarkdownString();
  shown.isTrusted = false;
  shown.supportHtml = false;
  shown.appendText(text.replace(IMAGE_MARKUP, ''));
  return shown;
}
