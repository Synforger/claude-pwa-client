/** The query `find-files`: the files in the window's folders whose path matches a glob, as absolute paths in order. The
 * glob is read from the folders (relative, no `..`), and what the window's own settings exclude stays excluded. A uri
 * that is not a file on disk is not given and is counted in `dropped`; the command puts the paths through the guard. */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';

const MAX_LIMIT = 200;

function globOf(args: HandArgs): string {
  const glob = args.glob;
  if (typeof glob !== 'string' || glob === '' || /^([/\\~]|[A-Za-z]:)/.test(glob) || glob.split(/[/\\]/).includes('..')) {
    throw new Error('args.glob must be a glob relative to the folders of the window');
  }
  return glob;
}

function limitOf(args: HandArgs): number {
  const max = args.max;
  if (typeof max !== 'number' || !Number.isInteger(max) || max < 1 || max > MAX_LIMIT) {
    throw new Error(`args.max must be a whole number from 1 to ${MAX_LIMIT}`);
  }
  return max;
}

async function find(args: HandArgs) {
  const glob = globOf(args);
  const max = limitOf(args);
  if (!vscode.workspace.workspaceFolders?.length) {
    throw new Error('this window has no folder open');
  }
  const found = await vscode.workspace.findFiles(glob, undefined, max);
  const files = found.filter((uri) => uri.scheme === 'file').map((uri) => uri.fsPath).sort();
  return { files, dropped: found.length - files.length };
}

export function findFiles(): Feature {
  return { queries: { 'find-files': find } };
}
