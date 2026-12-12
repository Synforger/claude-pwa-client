/**
 * The file a hand names, checked to lie in a folder this window has open. Called by the features that read a file for a
 * tab (`languageQueries.ts`): what the tab names outside the window is refused, as a link out of the window's folders
 * is, because the path is judged after the links in it are followed.
 */
import { realpath } from 'node:fs/promises';
import { sep } from 'node:path';
import * as vscode from 'vscode';
import type { HandArgs } from './feature';
import { fileOf } from './handFields';

/** The uri of the file `args` name; throws (the hand fails with the message) when it is not a file inside the window. */
export async function windowFile(args: HandArgs): Promise<vscode.Uri> {
  const file = fileOf(args);
  if (file === null) {
    throw new Error('args.file: must be an absolute path');
  }
  if ((vscode.workspace.workspaceFolders ?? []).length === 0) {
    throw new Error('this window has no folder open');
  }
  const real = await realpath(file).catch(() => {
    throw new Error(`${file} is not a file this window can read`);
  });
  if (!(await isInsideWindow(real))) {
    throw new Error(`${file} is outside the folders this window has open`);
  }
  return vscode.Uri.file(file);
}

async function isInsideWindow(real: string): Promise<boolean> {
  if (vscode.workspace.getWorkspaceFolder(vscode.Uri.file(real)) !== undefined) {
    return true;
  }
  // A folder opened by a link is another name for where the file's real path lies.
  for (const folder of vscode.workspace.workspaceFolders ?? []) {
    const root = await realpath(folder.uri.fsPath).catch(() => folder.uri.fsPath);
    if (real === root || real.startsWith(root.endsWith(sep) ? root : root + sep)) {
      return true;
    }
  }
  return false;
}
