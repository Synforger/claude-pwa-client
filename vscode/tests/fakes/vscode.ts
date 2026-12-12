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

export const Uri = {
  file: (path: string) => ({ scheme: 'file', fsPath: path }),
  from: ({ scheme, path }: { scheme: string; path: string }) => ({
    scheme,
    path,
    fsPath: path,
    toString: () => `${scheme}:${path}`,
  }),
};

type ContentProvider = { provideTextDocumentContent: (uri: { toString: () => string }) => string };

/** The providers of the text of documents that are not files, by scheme. */
export const contentProviders = new Map<string, ContentProvider>();

export class TabInputTextDiff {}

export class Disposable {
  constructor(readonly dispose: () => void) {}

  static from(...parts: { dispose: () => void }[]): Disposable {
    return new Disposable(() => parts.forEach((part) => part.dispose()));
  }
}

export class EventEmitter<T> {
  private readonly bus = new Event<T>();
  readonly fired: T[] = [];
  readonly event = this.bus.subscribe;
  readonly dispose = vi.fn();

  fire(value: T): void {
    this.fired.push(value);
    this.bus.fire(value);
  }
}

export class FileDecoration {
  constructor(
    readonly badge?: string,
    readonly tooltip?: string,
  ) {}
}

export class TreeItem {
  command?: { command: string; title: string; arguments?: unknown[] };
  tooltip?: string;
  description?: string;
  constructor(
    readonly label: string,
    readonly collapsibleState?: number,
  ) {}
}

export const TreeItemCollapsibleState = { None: 0 };
export const StatusBarAlignment = { Left: 1, Right: 2 };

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
  showInformationMessage: vi.fn(async (..._args: unknown[]): Promise<string | undefined> => undefined),
  showErrorMessage: vi.fn(async (..._args: unknown[]): Promise<string | undefined> => undefined),
  showInputBox: vi.fn(async (_options?: unknown): Promise<string | undefined> => undefined),
  registerFileDecorationProvider: vi.fn((_provider: unknown) => ({ dispose: vi.fn() })),
  createTreeView: vi.fn((_id: string, options: { treeDataProvider: unknown }) => ({
    ...options,
    title: undefined as string | undefined,
    dispose: vi.fn(),
  })),
  createQuickPick: vi.fn(() => fakeQuickPick()),
  createStatusBarItem: vi.fn((_alignment?: number, _priority?: number) => ({
    text: '',
    tooltip: undefined as string | undefined,
    show: vi.fn(),
    dispose: vi.fn(),
  })),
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

/** The commands an extension registered, by id, for a test to run as the editor does, and what `executeCommand` was
 * asked. */
export const registeredCommands = new Map<string, (...args: unknown[]) => unknown>();

export const commands = {
  registerCommand: vi.fn((id: string, handler: (...args: unknown[]) => unknown) => {
    registeredCommands.set(id, handler);
    return { dispose: vi.fn(() => registeredCommands.delete(id)) };
  }),
  executeCommand: vi.fn(async (..._args: unknown[]): Promise<unknown> => undefined),
};

/** A list the person chooses from: a test sets what they chose with `accept` and closes it with `hide`. */
export function fakeQuickPick() {
  const accepted = new Event<void>();
  const hidden = new Event<void>();
  const pick = {
    title: undefined as string | undefined,
    items: [] as { label: string }[],
    canSelectMany: false,
    ignoreFocusOut: false,
    selectedItems: [] as { label: string }[],
    show: vi.fn(),
    hide: vi.fn(() => hidden.fire()),
    dispose: vi.fn(),
    onDidAccept: accepted.subscribe,
    onDidHide: hidden.subscribe,
    /** The person chooses `labels` and confirms. */
    accept: (...labels: string[]) => {
      pick.selectedItems = pick.items.filter((item) => labels.includes(item.label));
      accepted.fire();
    },
  };
  return pick;
}

export const workspace = {
  name: 'project' as string | undefined,
  workspaceFolders: [{ name: 'project', uri: Uri.file('/work/project') }] as
    | { name: string; uri: { scheme: string; fsPath: string } }[]
    | undefined,
  getConfiguration: () => ({ get: (key: string, fallback: string) => settings[key] ?? fallback }),
  registerTextDocumentContentProvider: (scheme: string, provider: ContentProvider) => {
    contentProviders.set(scheme, provider);
    return { dispose: () => contentProviders.delete(scheme) };
  },
  onDidChangeConfiguration: events.configuration.subscribe,
  /** Reads a document the test put in `documents`; a file in none of them does not exist. */
  openTextDocument: vi.fn(async (uri: { fsPath: string }) => {
    const document = documents[uri.fsPath];
    if (!document) {
      throw new Error(`cannot open ${uri.fsPath}: no such file`);
    }
    return document;
  }),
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

// --- what the review marks of a tab (`reviewMarks.ts`) use: problems, lenses, hints and hovers ---

export class Position {
  constructor(
    readonly line: number,
    readonly character: number,
  ) {}
}

export const DiagnosticSeverity = { Error: 0, Warning: 1, Information: 2, Hint: 3 };

export class Diagnostic {
  source: string | undefined;

  constructor(
    readonly range: Range,
    readonly message: string,
    readonly severity: number,
  ) {}
}

export class CodeLens {
  constructor(
    readonly range: Range,
    readonly command: { title: string; command: string },
  ) {}
}

export class InlayHint {
  constructor(
    readonly position: Position,
    readonly label: string,
  ) {}
}

export class MarkdownString {
  value = '';
  isTrusted: boolean | undefined;
  supportHtml: boolean | undefined;

  /** Text as text: what the editor would read as markup is escaped, so the stand-in keeps the text and marks it. */
  appendText(text: string): MarkdownString {
    this.value += `text:${text}`;
    return this;
  }
}

export class Hover {
  constructor(
    readonly contents: MarkdownString[],
    readonly range: Range,
  ) {}
}

/** The collections of problems made, by name: a test reads what a file's list holds with `of`. */
export const diagnosticCollections: ReturnType<typeof makeCollection>[] = [];

function makeCollection(name: string) {
  const lists = new Map<string, Diagnostic[]>();
  return {
    name,
    set: vi.fn((uri: { fsPath: string }, list: Diagnostic[]) => void lists.set(uri.fsPath, list)),
    delete: vi.fn((uri: { fsPath: string }) => void lists.delete(uri.fsPath)),
    clear: vi.fn(() => lists.clear()),
    dispose: vi.fn(),
    of: (path: string) => lists.get(path),
    files: () => [...lists.keys()],
  };
}

export const languages = {
  createDiagnosticCollection: vi.fn((name: string) => {
    const collection = makeCollection(name);
    diagnosticCollections.push(collection);
    return collection;
  }),
  registerCodeLensProvider: vi.fn((_selector: unknown, _provider: unknown) => ({ dispose: vi.fn() })),
  registerInlayHintsProvider: vi.fn((_selector: unknown, _provider: unknown) => ({ dispose: vi.fn() })),
  registerHoverProvider: vi.fn((_selector: unknown, _provider: unknown) => ({ dispose: vi.fn() })),
};

/** A document of `lines` lines, each as long as `width`. */
export function fakeDocument(path: string, lines = 40, width = 20) {
  return {
    uri: Uri.file(path),
    lineCount: lines,
    lineAt: (_line: number) => ({ range: { end: { character: width } } }),
  };
}

export const documents: Record<string, ReturnType<typeof fakeDocument>> = {};
