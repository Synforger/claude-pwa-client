/** The query `notebook`: the cells of a notebook file, each with its kind, language and text. Only a file inside a
 * folder the window has open is read, since the cells are what the file holds. */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';
import { fileOf } from './handFields';
import { windowRealPath } from './windowFile';

const CELL_LIMIT = 200;
const TEXT_CHARS = 2000;

async function read(args: HandArgs) {
  const named = fileOf(args);
  if (!named) {
    throw new Error('args.file is required');
  }
  const file = await windowRealPath(named);
  const open = vscode.workspace.notebookDocuments.find(
    (notebook) => notebook.uri.fsPath === file || notebook.uri.fsPath === named,
  );
  const notebook = open ?? (await vscode.workspace.openNotebookDocument(vscode.Uri.file(file)));
  const cells = notebook.getCells().slice(0, CELL_LIMIT);
  return {
    cells: cells.map((cell) => ({
      index: cell.index,
      kind: cell.kind === vscode.NotebookCellKind.Code ? 'code' : 'markup',
      language: cell.document.languageId,
      text: cell.document.getText().slice(0, TEXT_CHARS),
    })),
  };
}

export function notebookCells(): Feature {
  return { queries: { notebook: read } };
}
