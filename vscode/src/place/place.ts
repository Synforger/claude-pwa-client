/**
 * Where the person is in a window: the file, the selected lines and the lines on screen. A computation over what the
 * editor says, with lines counted from 1.
 */
import type { WindowIdentity } from '../window/identity';

export interface LineRange {
  start: number;
  end: number;
}

/** The body the backend takes for a window's place. */
export interface Place {
  name: string;
  folder: string;
  /** Null when what is in front is not a file on disk: no editor, an untitled buffer, a diff, an output channel. */
  file: string | null;
  selection: LineRange | null;
  visible: LineRange | null;
  /** True when `file` is the source of a Markdown preview in front: the person reads it there, so no lines are given. */
  preview: boolean;
}

/** The place of a window as it is reported: where the person is, and what the extension tells the backend of itself. */
export interface ReportedPlace extends Place {
  protocol: number;
  /** The last hand the window could not carry out; left out until there is one. */
  last_error?: { kind: string; message: string };
}

/** A position as the editor counts it: both numbers from 0. */
interface EditorPosition {
  line: number;
  character: number;
}

interface EditorRange {
  start: EditorPosition;
  end: EditorPosition;
}

/** The parts of a `vscode.TextEditor` a place is read from. */
export interface EditorState {
  document: { uri: { scheme: string; fsPath: string } };
  selection: EditorRange & { isEmpty: boolean };
  visibleRanges: readonly EditorRange[];
}

/**
 * A Markdown preview in front, with the file it shows when that could be told (null when it could not).
 * `placeOf` takes it in place of the editor, which a preview does not have.
 */
export interface FrontPreview {
  file: string | null;
}

export function placeOf(
  window: WindowIdentity,
  editor: EditorState | undefined,
  isDiff: boolean,
  preview?: FrontPreview,
): Place {
  const place = { name: window.name, folder: window.folder };
  if (preview) {
    return { ...place, file: preview.file, selection: null, visible: null, preview: preview.file !== null };
  }
  if (!editor || isDiff || editor.document.uri.scheme !== 'file') {
    return { ...place, file: null, selection: null, visible: null, preview: false };
  }
  const first = editor.visibleRanges[0];
  const last = editor.visibleRanges[editor.visibleRanges.length - 1];
  return {
    ...place,
    file: editor.document.uri.fsPath,
    selection: editor.selection.isEmpty ? null : selectedLines(editor.selection),
    // Folded regions split what is on screen into several ranges; the first and last line are what is reported.
    visible: first && last ? { start: first.start.line + 1, end: last.end.line + 1 } : null,
    preview: false,
  };
}

/**
 * The file a Markdown preview shows. The preview's tab is titled `<word for preview> <file name>`, and the word changes
 * with the language of the editor, so the last word of the title is taken as the file name. The file is the one open
 * file of that name among `openPaths`; with none, or with two of the same name in different folders, it cannot be
 * told and the answer is null.
 */
export function previewSource(tabTitle: string, openPaths: Iterable<string>): string | null {
  const name = tabTitle.trim().split(/\s+/).pop();
  if (!name) {
    return null;
  }
  const found = new Set([...openPaths].filter((path) => path.split(/[\\/]/).pop() === name));
  return found.size === 1 ? [...found][0]! : null;
}

function selectedLines({ start, end }: EditorRange): LineRange {
  // Selecting whole lines leaves the end before the first character of the line below, which holds nothing selected.
  const endsBeforeItsLine = end.character === 0 && end.line > start.line;
  return { start: start.line + 1, end: endsBeforeItsLine ? end.line : end.line + 1 };
}
