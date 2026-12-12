/**
 * The file a hand names, as this window may read it: its real path, inside a folder the window has open. Called by the
 * hands that read what a file holds (the variables of a debugger stopped in it, the cells of a notebook), so that a tab
 * never reads past the folders the person opened, by a link or a `..` in the path.
 */
import { realpath } from 'node:fs/promises';
import * as vscode from 'vscode';

/** The real path of `path`. Throws when the window has no folder open, or the file is outside every folder it has. */
export async function windowFile(path: string): Promise<string> {
  if (!vscode.workspace.workspaceFolders?.length) {
    throw new Error('this window has no folder open');
  }
  const real = await realpath(path);
  if (!vscode.workspace.getWorkspaceFolder(vscode.Uri.file(real))) {
    throw new Error('the file is outside the folders this window has open');
  }
  return real;
}
