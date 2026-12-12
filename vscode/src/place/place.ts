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

export function placeOf(window: WindowIdentity, editor: EditorState | undefined, isDiff: boolean): Place {
  const place = { name: window.name, folder: window.folder };
  if (!editor || isDiff || editor.document.uri.scheme !== 'file') {
    return { ...place, file: null, selection: null, visible: null };
  }
  const first = editor.visibleRanges[0];
  const last = editor.visibleRanges[editor.visibleRanges.length - 1];
  return {
    ...place,
    file: editor.document.uri.fsPath,
    selection: editor.selection.isEmpty ? null : selectedLines(editor.selection),
    // Folded regions split what is on screen into several ranges; the first and last line are what is reported.
    visible: first && last ? { start: first.start.line + 1, end: last.end.line + 1 } : null,
  };
}

function selectedLines({ start, end }: EditorRange): LineRange {
  // Selecting whole lines leaves the end before the first character of the line below, which holds nothing selected.
  const endsBeforeItsLine = end.character === 0 && end.line > start.line;
  return { start: start.line + 1, end: endsBeforeItsLine ? end.line : end.line + 1 };
}
