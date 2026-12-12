/**
 * The queries a tab asks of the language servers in the window: where a name is defined, used, implemented or typed,
 * who calls a function and what it calls, the symbols of a file and its problems. Each is answered from what the
 * editor's own providers know, in the shapes of `languageAnswers.ts`, for a file inside the window (`windowFiles.ts`).
 */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';
import { namedPlacesOf, placesOf, problemsOf, symbolsOf } from './languageAnswers';
import type { Found, FoundProblem, FoundSymbol } from './languageAnswers';
import { windowFile } from './windowFiles';

/** The editor's commands that find the places of a name, by the kind of the query. */
const PLACE_COMMANDS = {
  definition: 'vscode.executeDefinitionProvider',
  references: 'vscode.executeReferenceProvider',
  implementation: 'vscode.executeImplementationProvider',
  'type-definition': 'vscode.executeTypeDefinitionProvider',
} as const;

interface Called {
  name: string;
  uri: vscode.Uri;
  selectionRange: vscode.Range;
}

export function languageQueries(): Feature {
  const places = (command: string) => async (args: HandArgs) => {
    const { uri, position } = await placeOf(args);
    const found = await vscode.commands.executeCommand<Found[]>(command, uri, position);
    const { places: locations, dropped } = placesOf(found ?? []);
    return { locations, dropped };
  };
  return {
    queries: {
      definition: places(PLACE_COMMANDS.definition),
      references: places(PLACE_COMMANDS.references),
      implementation: places(PLACE_COMMANDS.implementation),
      'type-definition': places(PLACE_COMMANDS['type-definition']),
      calls: async (args) => {
        const direction = directionOf(args);
        const { uri, position } = await placeOf(args);
        const [item] =
          (await vscode.commands.executeCommand<vscode.CallHierarchyItem[]>('vscode.prepareCallHierarchy', uri, position)) ?? [];
        const { named, dropped } = namedPlacesOf(item ? await callsOf(item, direction) : []);
        return { calls: named, dropped };
      },
      symbols: async (args) => {
        const uri = await windowFile(args);
        const found = await vscode.commands.executeCommand<FoundSymbol[]>('vscode.executeDocumentSymbolProvider', uri);
        return { symbols: symbolsOf(found ?? [], (kind) => vscode.SymbolKind[kind] ?? 'Null') };
      },
      problems: async (args) => {
        const uri = await windowFile(args);
        return { problems: problemsOf(vscode.languages.getDiagnostics(uri) as FoundProblem[]) };
      },
    },
  };
}

/** The file of a hand and the place in it: the column given, else the first character that is not a space. */
async function placeOf(args: HandArgs): Promise<{ uri: vscode.Uri; position: vscode.Position }> {
  const uri = await windowFile(args);
  const { line, column } = args;
  if (!isCounted(line) || !(column === undefined || column === null || isCounted(column))) {
    throw new Error('args.line and args.column: must be whole numbers counted from 1');
  }
  const document = await vscode.workspace.openTextDocument(uri);
  if (line > document.lineCount) {
    throw new Error(`args.line: ${line} is past the last line (${document.lineCount})`);
  }
  const character = typeof column === 'number' ? column - 1 : document.lineAt(line - 1).firstNonWhitespaceCharacterIndex;
  return { uri, position: new vscode.Position(line - 1, character) };
}

/** What the item calls, or what calls it, as the items they are. */
async function callsOf(item: vscode.CallHierarchyItem, direction: 'in' | 'out'): Promise<Called[]> {
  if (direction === 'in') {
    const calls = await vscode.commands.executeCommand<vscode.CallHierarchyIncomingCall[]>('vscode.provideIncomingCalls', item);
    return (calls ?? []).map((call) => call.from);
  }
  const calls = await vscode.commands.executeCommand<vscode.CallHierarchyOutgoingCall[]>('vscode.provideOutgoingCalls', item);
  return (calls ?? []).map((call) => call.to);
}

function directionOf(args: HandArgs): 'in' | 'out' {
  if (args.direction !== 'in' && args.direction !== 'out') {
    throw new Error('args.direction: must be in or out');
  }
  return args.direction;
}

function isCounted(value: unknown): value is number {
  return Number.isInteger(value) && (value as number) >= 1;
}
