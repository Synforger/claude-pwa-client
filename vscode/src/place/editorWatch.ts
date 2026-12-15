/** Reads the window's current place from the editor, and tells when it may have changed. */
import * as vscode from 'vscode';
import type { WindowIdentity } from '../window/identity';
import { placeOf, previewSource, type Place } from './place';

export function readPlace(window: WindowIdentity): Place {
  const tab = vscode.window.tabGroups.activeTabGroup.activeTab;
  const input = tab?.input;
  const preview = tab && isMarkdownPreview(input) ? { file: previewSource(tab.label, openFiles()) } : undefined;
  return placeOf(window, vscode.window.activeTextEditor, input instanceof vscode.TabInputTextDiff, preview);
}

// The webview of VS Code's own Markdown preview; the viewType carries a prefix the editor adds.
function isMarkdownPreview(input: unknown): boolean {
  return input instanceof vscode.TabInputWebview && input.viewType.includes('markdown.preview');
}

/** The files on disk that are open in a tab, or loaded as text documents. */
function openFiles(): Set<string> {
  const paths = new Set<string>();
  for (const group of vscode.window.tabGroups.all) {
    for (const tab of group.tabs) {
      if (tab.input instanceof vscode.TabInputText && tab.input.uri.scheme === 'file') {
        paths.add(tab.input.uri.fsPath);
      }
    }
  }
  for (const document of vscode.workspace.textDocuments) {
    if (document.uri.scheme === 'file') {
      paths.add(document.uri.fsPath);
    }
  }
  return paths;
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
