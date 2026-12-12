/**
 * What the language queries need of `vscode` beyond the shared stand-in (`../fakes/vscode.ts`): the editor's commands, its
 * diagnostics, positions, the names of symbol kinds, the folders a file lies in and the text of a document. A test file
 * puts it on the stand-in with `vi.mock('vscode', async (original) => (await import('./languageFake')).withLanguage(await original()))`.
 */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';

export const commands = { executeCommand: vi.fn() };
export const languages = { getDiagnostics: vi.fn() };

export class Position {
  constructor(
    readonly line: number,
    readonly character: number,
  ) {}
}

/** The names of the symbol kinds by their numbers, as the editor's own enum reads both ways. */
export const SymbolKind: Record<number, string> = { 4: 'Class', 5: 'Method', 11: 'Function', 12: 'Variable' };

/** A document of a file on disk: its lines, and the first character of each that is not a space. */
function openedDocument(uri: { fsPath: string }) {
  const lines = readFileSync(uri.fsPath, 'utf8').split('\n');
  return {
    lineCount: lines.length,
    lineAt: (line: number) => ({ firstNonWhitespaceCharacterIndex: lines[line]!.length - lines[line]!.trimStart().length }),
  };
}

/** `original` with the parts above; the stand-in's own `workspace` stays the one object a test sets the folders on. */
export function withLanguage<Original extends { workspace: object }>(original: Original) {
  const workspace = Object.assign(original.workspace, {
    openTextDocument: vi.fn(async (uri: { fsPath: string }) => openedDocument(uri)),
    getWorkspaceFolder: (uri: { fsPath: string }) =>
      (original.workspace as { workspaceFolders?: { uri: { fsPath: string } }[] }).workspaceFolders?.find((folder) =>
        uri.fsPath.startsWith(`${folder.uri.fsPath}/`),
      ),
  });
  return { ...original, workspace, commands, languages, Position, SymbolKind };
}
