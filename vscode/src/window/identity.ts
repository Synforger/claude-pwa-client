/**
 * Who this editor window is to the backend: an id made anew at each start, and the workspace's name and folder.
 * Called once by the extension when it starts.
 */
import { randomUUID } from 'node:crypto';
import * as vscode from 'vscode';

/** The backend refuses an empty name, so a window with nothing open is still called something. */
const NAMELESS_WINDOW = 'untitled window';

export interface WindowIdentity {
  /** The backend takes letters, digits, `-` and `_`, at most 64 of them. */
  id: string;
  name: string;
  /** Absolute path of the first workspace folder, or an empty string when no folder of this computer is open. */
  folder: string;
}

export function newWindowIdentity(): WindowIdentity {
  const first = vscode.workspace.workspaceFolders?.[0];
  return {
    id: randomUUID(),
    name: first?.name || vscode.workspace.name || NAMELESS_WINDOW,
    folder: first?.uri.scheme === 'file' ? first.uri.fsPath : '',
  };
}
