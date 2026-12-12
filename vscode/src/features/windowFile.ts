/**
 * The file a hand names, as this window may read it: inside a folder the window has open, judged by its real path, so
 * that a tab never reads past the folders the person opened, by a link or a `..` in the path, and also when the folder
 * itself is opened by a link. Called by the hands that read a file for a tab (`languageQueries.ts`, `debugState.ts`,
 * `notebookCells.ts`).
 */
import { realpath } from 'node:fs/promises';
import { sep } from 'node:path';
import * as vscode from 'vscode';
import type { HandArgs } from './feature';
import { fileOf } from './handFields';

/** The real path of `file`. Throws (the hand fails with the message) when the window has no folder open, or the file is not there or is outside every folder it has. */
export async function windowRealPath(file: string): Promise<string> {
  if ((vscode.workspace.workspaceFolders ?? []).length === 0) {
    throw new Error('this window has no folder open');
  }
  const real = await realpath(file).catch(() => {
    throw new Error(`${file} is not a file this window can read`);
  });
  if (!(await isInsideWindow(real))) {
    throw new Error(`${file} is outside the folders this window has open`);
  }
  return real;
}

/** The uri of the file `args` name; throws like `windowRealPath`, and when `args.file` is not an absolute path. */
export async function windowFile(args: HandArgs): Promise<vscode.Uri> {
  const file = fileOf(args);
  if (file === null) {
    throw new Error('args.file: must be an absolute path');
  }
  await windowRealPath(file);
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
