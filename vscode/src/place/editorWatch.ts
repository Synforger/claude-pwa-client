/** Reads the window's current place from the editor, and tells when it may have changed. */
import * as vscode from 'vscode';
import type { WindowIdentity } from '../window/identity';
import { placeOf, type Place } from './place';

export function readPlace(window: WindowIdentity): Place {
  const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
  return placeOf(window, vscode.window.activeTextEditor, input instanceof vscode.TabInputTextDiff);
}

export function watchPlace(onChange: () => void): vscode.Disposable {
  return vscode.Disposable.from(
    vscode.window.onDidChangeActiveTextEditor(onChange),
    vscode.window.onDidChangeTextEditorSelection(onChange),
    vscode.window.onDidChangeTextEditorVisibleRanges(onChange),
    // Moving between a file and a diff of the same file changes only the tab.
    vscode.window.tabGroups.onDidChangeTabs(onChange),
  );
}
