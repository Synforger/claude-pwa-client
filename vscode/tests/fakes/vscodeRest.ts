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
