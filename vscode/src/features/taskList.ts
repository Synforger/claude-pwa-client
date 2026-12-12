/** The query `tasks`: the tasks the window can run. A window that is not trusted lists none and says so. */
import * as vscode from 'vscode';
import type { Feature } from './feature';

async function list() {
  if (!vscode.workspace.isTrusted) {
    return { tasks: [], trusted: false };
  }
  const found = await vscode.tasks.fetchTasks();
  return { tasks: found.map((task) => ({ name: task.name, source: task.source })), trusted: true };
}

export function taskList(): Feature {
  return { queries: { tasks: list } };
}
