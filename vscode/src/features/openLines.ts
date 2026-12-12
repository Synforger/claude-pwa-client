/** The hand `open`: show a file in the editor, at some lines. */
import * as vscode from 'vscode';
import type { Feature, HandData } from './feature';
import { fileOf, linesOf } from './handFields';
import { lineRange } from './lineRange';

async function open(hand: HandData): Promise<void> {
  const file = fileOf(hand);
  if (!file) {
    return;
  }
  const lines = linesOf(hand);
  const uri = vscode.Uri.file(file);
  const shown = vscode.window.visibleTextEditors.find(
    (editor) => editor.document.uri.scheme === 'file' && editor.document.uri.fsPath === uri.fsPath,
  );
  // The focus stays where it is: the person may be typing in the side panel.
  const editor = await vscode.window.showTextDocument(uri, { viewColumn: shown?.viewColumn, preserveFocus: true });
  if (lines) {
    editor.revealRange(lineRange(lines), vscode.TextEditorRevealType.InCenter);
  }
}

export function openLines(): Feature {
  return { actions: { open } };
}
