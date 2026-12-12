/** A stand-in for the `vscode` module with the parts the extension uses, and handles for a test to drive them. */
import { vi } from 'vitest';

class Event<T> {
  private listeners = new Set<(value: T) => void>();

  readonly subscribe = (listener: (value: T) => void): { dispose: () => void } => {
    this.listeners.add(listener);
    return { dispose: () => this.listeners.delete(listener) };
  };

  fire(value: T): void {
    for (const listener of this.listeners) {
      listener(value);
    }
  }
}

export class Range {
  constructor(
    readonly startLine: number,
    readonly startCharacter: number,
    readonly endLine: number,
    readonly endCharacter: number,
  ) {}
}

export const Uri = { file: (path: string) => ({ scheme: 'file', fsPath: path }) };

export class TabInputTextDiff {}

export class Disposable {
  constructor(readonly dispose: () => void) {}

  static from(...parts: { dispose: () => void }[]): Disposable {
    return new Disposable(() => parts.forEach((part) => part.dispose()));
  }
}

export const OverviewRulerLane = { Full: 7 };
export const CommentMode = { Editing: 0, Preview: 1 };
export const CommentThreadCollapsibleState = { Collapsed: 0, Expanded: 1 };

/** What the editor throws for a command the person gave up: it is not reported to the person as a failure. */
export class CancellationError extends Error {
  constructor() {
    super('Canceled');
    this.name = 'Canceled';
  }
}
export const TextEditorRevealType = { InCenter: 1 };

export const events = {
  activeEditor: new Event<unknown>(),
  selection: new Event<unknown>(),
  visibleRanges: new Event<unknown>(),
  visibleEditors: new Event<unknown[]>(),
  tabs: new Event<unknown>(),
  configuration: new Event<{ affectsConfiguration: (key: string) => boolean }>(),
};

/** An editor showing `path`, with the cursor on its first line and lines 1 to 40 on screen unless told otherwise. */
export function fakeEditor(path: string, { scheme = 'file', selection = [0, 0, 0, 0], visible = [0, 39] } = {}) {
  const [startLine, startCharacter, endLine, endCharacter] = selection as [number, number, number, number];
  return {
    document: { uri: { scheme, fsPath: path } },
    selection: {
      start: { line: startLine, character: startCharacter },
      end: { line: endLine, character: endCharacter },
      isEmpty: startLine === endLine && startCharacter === endCharacter,
    },
    visibleRanges: [{ start: { line: visible[0]!, character: 0 }, end: { line: visible[1]!, character: 0 } }],
    viewColumn: 1,
    setDecorations: vi.fn(),
    revealRange: vi.fn(),
  };
}

export const settings: Record<string, string> = {};

export const window = {
  activeTextEditor: undefined as ReturnType<typeof fakeEditor> | undefined,
  visibleTextEditors: [] as ReturnType<typeof fakeEditor>[],
  tabGroups: {
    activeTabGroup: { activeTab: undefined as { input: unknown } | undefined },
    onDidChangeTabs: events.tabs.subscribe,
  },
  onDidChangeActiveTextEditor: events.activeEditor.subscribe,
  onDidChangeTextEditorSelection: events.selection.subscribe,
  onDidChangeTextEditorVisibleRanges: events.visibleRanges.subscribe,
  onDidChangeVisibleTextEditors: events.visibleEditors.subscribe,
  createOutputChannel: vi.fn(() => ({ appendLine: vi.fn(), dispose: vi.fn() })),
  createTextEditorDecorationType: vi.fn((options: { backgroundColor: string }) => ({ ...options, dispose: vi.fn() })),
  registerWebviewViewProvider: vi.fn((_id: string, _provider: unknown, _options: unknown) => ({ dispose: vi.fn() })),
  showTextDocument: vi.fn(async (uri: { fsPath: string }, _options: unknown) => fakeEditor(uri.fsPath)),
  showWarningMessage: vi.fn(),
  showInformationMessage: vi.fn(),
  showErrorMessage: vi.fn(),
};

export interface FakeCommentThread {
  uri: { fsPath: string };
  range: Range;
  comments: { body: string; mode: number; author: { name: string } }[];
  label: string | undefined;
  collapsibleState: number | undefined;
  dispose: ReturnType<typeof vi.fn>;
}

/** The threads each comment controller has made, in order, whether or not they were disposed since. */
export const commentThreads: FakeCommentThread[] = [];

export const comments = {
  createCommentController: vi.fn((id: string, label: string) => ({
    id,
    label,
    createCommentThread: vi.fn((uri: { fsPath: string }, range: Range, thread: FakeCommentThread['comments']) => {
      const made: FakeCommentThread = { uri, range, comments: thread, label: undefined, collapsibleState: undefined, dispose: vi.fn() };
      commentThreads.push(made);
      return made;
    }),
    dispose: vi.fn(),
  })),
};

/** The commands an extension registered, by id, for a test to run as the editor does. */
export const registeredCommands = new Map<string, (...args: unknown[]) => unknown>();

export const commands = {
  registerCommand: vi.fn((id: string, handler: (...args: unknown[]) => unknown) => {
    registeredCommands.set(id, handler);
    return { dispose: () => registeredCommands.delete(id) };
  }),
};

export const workspace = {
  name: 'project' as string | undefined,
  workspaceFolders: [{ name: 'project', uri: Uri.file('/work/project') }] as
    | { name: string; uri: { scheme: string; fsPath: string } }[]
    | undefined,
  getConfiguration: () => ({ get: (key: string, fallback: string) => settings[key] ?? fallback }),
  onDidChangeConfiguration: events.configuration.subscribe,
};

/** A webview view as the editor hands it to its provider. */
export function fakeView() {
  const received = new Event<unknown>();
  const webview = {
    options: {},
    html: '',
    postMessage: vi.fn(async (_message: unknown) => true),
    onDidReceiveMessage: received.subscribe,
  };
  return {
    webview,
    onDidDispose: () => ({ dispose: () => {} }),
    /** The page's script sends the extension a message. */
    send: (message: unknown) => received.fire(message),
  };
}
