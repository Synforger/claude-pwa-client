/** Carries out in the editor what a tab asked for. */
import * as vscode from 'vscode';
import type { IdeAction } from './ideAction';
import { lineRange } from './lineRange';
import type { Marks } from './marks';

export async function performAction(action: IdeAction, marks: Marks): Promise<void> {
  switch (action.kind) {
    case 'open': {
      const uri = vscode.Uri.file(action.file);
      const shown = vscode.window.visibleTextEditors.find(
        (editor) => editor.document.uri.scheme === 'file' && editor.document.uri.fsPath === uri.fsPath,
      );
      // The focus stays where it is: the person may be typing in the side panel.
      const editor = await vscode.window.showTextDocument(uri, { viewColumn: shown?.viewColumn, preserveFocus: true });
      if (action.lines) {
        editor.revealRange(lineRange(action.lines), vscode.TextEditorRevealType.InCenter);
      }
      return;
    }
    case 'mark':
      marks.add(action.file, action.lines, action.color);
      return;
    case 'clear':
      marks.clear(action.file);
      return;
  }
}
