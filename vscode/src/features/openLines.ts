/** The hand `open`: show a file in the editor, at some lines. */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';
import { fileOf, linesOf } from './handFields';
import { lineRange } from './lineRange';

async function open(args: HandArgs): Promise<void> {
  const file = fileOf(args);
  if (!file) {
    return;
  }
  const lines = linesOf(args);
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
