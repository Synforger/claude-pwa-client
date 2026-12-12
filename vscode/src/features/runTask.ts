/** The hand `run-task`: run the task of this name, but only when the person presses the button of a confirmation that
 * shows the task's name and its whole command line. Pressing nothing runs nothing. */
import * as vscode from 'vscode';
import type { Feature, HandArgs } from './feature';
import { confirmed } from './modalConfirm';
import { commandText } from './taskCommand';

const RUN_BUTTON = 'Run task';

async function run(args: HandArgs): Promise<void> {
  const name = typeof args.name === 'string' ? args.name : '';
  if (name === '') {
    return;
  }
  if (!vscode.workspace.isTrusted) {
    throw new Error('this window is not trusted: it runs no task');
  }
  const named = (await vscode.tasks.fetchTasks()).filter((task) => task.name === name);
  if (named.length !== 1) {
    throw new Error(named.length === 0 ? `no task is named ${name}` : `${named.length} tasks are named ${name}`);
  }
  const task = named[0]!;
  const detail = `Task: ${task.name} (${task.source})\nCommand: ${commandText(task)}`;
  if (await confirmed('A tab asks to run a task.', detail, RUN_BUTTON)) {
    await vscode.tasks.executeTask(task);
  }
}

export function runTask(): Feature {
  return { actions: { 'run-task': run } };
}
