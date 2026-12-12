/**
 * The shapes the language queries answer with, made from what the editor's providers return: places with lines counted
 * from 1, symbols with the name of their kind, problems with a word for their severity. Pure: it touches nothing of the
 * editor. Called by `languageQueries.ts`.
 */

/** The most places a query answers with; the rest are counted in `dropped`. */
export const MAX_PLACES = 500;
/** The most symbols of a file. */
export const MAX_SYMBOLS = 1000;
/** The most problems of a file. */
export const MAX_PROBLEMS = 500;
/** The most characters of a problem's message. */
export const MAX_MESSAGE_CHARS = 300;

/** Severity as a word. Index = the editor's number (error 0 … hint 3). */
const SEVERITIES = ['error', 'warning', 'info', 'hint'] as const;

interface Position {
  line: number;
}
interface Range {
  start: Position;
  end: Position;
}
interface FileUri {
  scheme: string;
  fsPath: string;
}

/** A range of a file, as the tab reads it: lines counted from 1, the end line included. */
export interface Place {
  file: string;
  start: number;
  end: number;
}

/** What a provider returns for a place: a location, or a link that names where it leads. */
export type Found = { uri: FileUri; range: Range } | { targetUri: FileUri; targetSelectionRange?: Range; targetRange: Range };

export interface Places {
  places: Place[];
  /** How many the editor found that are not in `places`: more than the cap, or not a file on disk. */
  dropped: number;
}

/** The place of each found location, a link by where it leads (its selection, else its whole range). */
export function placesOf(found: readonly Found[]): Places {
  const places: Place[] = [];
  let dropped = 0;
  for (const item of found) {
    const [uri, range] =
      'targetUri' in item ? [item.targetUri, item.targetSelectionRange ?? item.targetRange] : [item.uri, item.range];
    if (uri.scheme !== 'file' || places.length >= MAX_PLACES) {
      dropped += 1;
    } else {
      places.push(placeOf(uri, range));
    }
  }
  return { places, dropped };
}

/** The place of a named item of a call hierarchy (its name's range). */
export function namedPlacesOf(
  found: readonly { name: string; uri: FileUri; selectionRange: Range }[],
): { named: (Place & { name: string })[]; dropped: number } {
  const { places, dropped } = placesOf(found.map((item) => ({ uri: item.uri, range: item.selectionRange })));
  const names = found.filter((item) => item.uri.scheme === 'file').map((item) => item.name);
  return { named: places.map((place, at) => ({ name: names[at]!, ...place })), dropped };
}

export interface FileSymbol {
  name: string;
  kind: string;
  start: number;
  end: number;
  parent: string | null;
}

/** What a document symbol provider returns: a tree of symbols, or a flat list that names each one's container. */
export type FoundSymbol =
  | { name: string; kind: number; range: Range; children?: readonly FoundSymbol[] }
  | { name: string; kind: number; location: { range: Range }; containerName?: string };

/** The symbols one after the other as a tree reads from its top, with the name of the parent of each. */
export function symbolsOf(found: readonly FoundSymbol[], kindName: (kind: number) => string): FileSymbol[] {
  const symbols: FileSymbol[] = [];
  const add = (list: readonly FoundSymbol[], parent: string | null): void => {
    for (const symbol of list) {
      if (symbols.length >= MAX_SYMBOLS) {
        return;
      }
      const flat = 'location' in symbol;
      const range = flat ? symbol.location.range : symbol.range;
      symbols.push({
        name: symbol.name,
        kind: kindName(symbol.kind),
        start: range.start.line + 1,
        end: range.end.line + 1,
        parent: flat ? symbol.containerName || null : parent,
      });
      if (!flat) {
        add(symbol.children ?? [], symbol.name);
      }
    }
  };
  add(found, null);
  return symbols;
}

export interface FileProblem {
  start: number;
  end: number;
  severity: (typeof SEVERITIES)[number];
  message: string;
  source: string | null;
}

/** What the editor knows of a file's diagnostics. */
export interface FoundProblem {
  range: Range;
  severity: number;
  message: string;
  source?: string;
}

/** The problems of a file from its first line down, a message cut to `MAX_MESSAGE_CHARS` characters. */
export function problemsOf(found: readonly FoundProblem[]): FileProblem[] {
  return found
    .map((problem) => ({
      start: problem.range.start.line + 1,
      end: problem.range.end.line + 1,
      severity: SEVERITIES[problem.severity] ?? 'info',
      message: [...problem.message].slice(0, MAX_MESSAGE_CHARS).join(''),
      source: problem.source || null,
    }))
    .sort((one, other) => one.start - other.start)
    .slice(0, MAX_PROBLEMS);
}

function placeOf(uri: FileUri, range: Range): Place {
  return { file: uri.fsPath, start: range.start.line + 1, end: range.end.line + 1 };
}
