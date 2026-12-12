/**
 * The stand-in for `vscode` the tests of the hands of the debugger, tasks, links, review marks, timelines, files and
 * notebooks use: everything of `./vscode`, with the parts those hands need added to it. A test file mocks `vscode` with
 * this module (`vi.mock('vscode', () => import('../fakes/vscodeRest'))`).
 */
import { vi } from 'vitest';
import { Uri, workspace } from './vscode';

export * from './vscode';

/** A file path or a link as the editor's `Uri` holds it, for what the hands read. */
Object.assign(Uri, {
  parse: (text: string) => ({ scheme: text.split(':')[0], fsPath: text, toString: () => text }),
});

export class SourceBreakpoint {
  constructor(
    readonly location: { uri: { scheme: string; fsPath: string }; range: { start: { line: number } } },
    readonly enabled = true,
    readonly condition?: string,
  ) {}
}

export const debug = {
  breakpoints: [] as SourceBreakpoint[],
  activeDebugSession: undefined as ReturnType<typeof fakeSession> | undefined,
  activeStackItem: undefined as { session: { id: string }; threadId: number } | undefined,
};

/** A debug session whose adapter answers each request of `answers` by its name (a function is called with the args). */
export function fakeSession(answers: Record<string, unknown>, id = 's1') {
  return {
    id,
    customRequest: vi.fn(async (command: string, args?: unknown) => {
      const answer = answers[command];
      if (answer instanceof Error) {
        throw answer;
      }
      return typeof answer === 'function' ? answer(args) : answer;
    }),
  };
}

export const tasks = {
  fetchTasks: vi.fn(async (): Promise<unknown[]> => []),
  executeTask: vi.fn(async (_task: unknown) => ({})),
};

/** A task of the editor: a name, where it came from and what it executes. */
export function fakeTask(name: string, execution?: unknown, source = 'Workspace') {
  return { name, source, execution };
}

/** The part of `workspace` the hands read, changed by a test: the window's trust, folders and the folder of a path. */
Object.assign(workspace, {
  isTrusted: true,
  getWorkspaceFolder: (uri: { fsPath: string }) =>
    workspace.workspaceFolders?.find(
      (folder) => uri.fsPath === folder.uri.fsPath || uri.fsPath.startsWith(`${folder.uri.fsPath}/`),
    ),
});

/** The window is trusted (the default) or not. */
export function setTrusted(trusted: boolean): void {
  Object.assign(workspace, { isTrusted: trusted });
}

export const env = { openExternal: vi.fn(async (_target: unknown) => true) };

/** A source control of the Source Control view, with the one group a test reads. */
export const scm = {
  createSourceControl: vi.fn((id: string, label: string) => {
    const groups: { id: string; label: string; hideWhenEmpty?: boolean; resourceStates: unknown[] }[] = [];
    return {
      id,
      label,
      inputBox: { visible: true },
      groups,
      createResourceGroup: (groupId: string, groupLabel: string) => {
        const group = { id: groupId, label: groupLabel, resourceStates: [] as unknown[] };
        groups.push(group);
        return group;
      },
      dispose: vi.fn(),
    };
  }),
};

export class EventEmitter<T> {
  private listeners = new Set<(value: T) => void>();
  readonly event = (listener: (value: T) => void) => {
    this.listeners.add(listener);
    return { dispose: () => this.listeners.delete(listener) };
  };
  fire(value: T): void {
    this.listeners.forEach((listener) => listener(value));
  }
  dispose = vi.fn();
}

export class TimelineItem {
  id?: string;
  tooltip?: string;
  constructor(
    readonly label: string,
    readonly timestamp: number,
  ) {}
}

/** The timeline providers registered, by id. */
export const timelineProviders = new Map<
  string,
  { label: string; scheme: string; provider: { onDidChangeTimeline: unknown; provideTimeline: (uri: { fsPath: string }) => { items: TimelineItem[] } } }
>();
export const registerTimelineProvider = vi.fn((id: string, label: string, scheme: string, provider: never) => {
  timelineProviders.set(id, { label, scheme, provider });
  return { dispose: () => timelineProviders.delete(id) };
});
Object.assign(workspace, { registerTimelineProvider });

/** A notebook document of the editor with the cells given as `[kind, language, text]` (kind 2 is code, 1 markup). */
export function fakeNotebook(path: string, cells: [number, string, string][]) {
  return {
    uri: { scheme: 'file', fsPath: path },
    getCells: () =>
      cells.map(([kind, languageId, text], index) => ({ index, kind, document: { languageId, getText: () => text } })),
  };
}

export const NotebookCellKind = { Markup: 1, Code: 2 };

export const findFiles = vi.fn(async (_glob: string, _exclude?: unknown, _max?: number): Promise<unknown[]> => []);
export const openNotebookDocument = vi.fn(async (_uri: unknown): Promise<ReturnType<typeof fakeNotebook>> => {
  throw new Error('no notebook opened');
});
export const notebookDocuments: ReturnType<typeof fakeNotebook>[] = [];
Object.assign(workspace, { findFiles, openNotebookDocument, notebookDocuments });
