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

export class EventEmitter<T> {
  private readonly bus = new Event<T>();
  readonly fired: T[] = [];
  readonly event = this.bus.subscribe;

  fire(value: T): void {
    this.fired.push(value);
    this.bus.fire(value);
  }

  dispose(): void {}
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

/** The commands the extension registered, by name, and what `executeCommand` was asked. */
export const registeredCommands = new Map<string, (...args: unknown[]) => unknown>();
export const commands = {
  registerCommand: vi.fn((name: string, handler: (...args: unknown[]) => unknown) => {
    registeredCommands.set(name, handler);
    return { dispose: () => registeredCommands.delete(name) };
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
