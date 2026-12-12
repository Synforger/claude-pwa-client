import { beforeEach, expect, test, vi } from 'vitest';
import { runTask } from '../../src/features/runTask';
import { taskList } from '../../src/features/taskList';
import { fakeTask, setTrusted, tasks, window } from '../fakes/vscodeRest';
import { actionEvent, featuresOf, queryEvent } from './support';

vi.mock('vscode', () => import('../fakes/vscodeRest'));

const build = fakeTask('build', { commandLine: 'make -j8 && make deploy' });

beforeEach(() => {
  vi.clearAllMocks();
  setTrusted(true);
  tasks.fetchTasks.mockResolvedValue([build, fakeTask('lint', { command: 'eslint', args: ['.'] }, 'npm')]);
  window.showWarningMessage.mockResolvedValue(undefined);
});

test('run-task runs the task only when the person presses the button of a modal that shows its name and whole command', async () => {
  const { set } = featuresOf({ runTask });
  window.showWarningMessage.mockResolvedValue('Run task');

  await set.handle(actionEvent({ kind: 'run-task', name: 'build' }));

  const [, options] = window.showWarningMessage.mock.calls[0]!;
  expect(options).toEqual({ modal: true, detail: 'Task: build (Workspace)\nCommand: make -j8 && make deploy' });
  expect(tasks.executeTask).toHaveBeenCalledExactlyOnceWith(build);
});

test.each([undefined, 'Cancel'])('run-task runs nothing when the person does not press its button (%s)', async (pressed) => {
  const { set } = featuresOf({ runTask });
  window.showWarningMessage.mockResolvedValue(pressed);

  await set.handle(actionEvent({ kind: 'run-task', name: 'build' }));

  expect(window.showWarningMessage).toHaveBeenCalledOnce();
  expect(tasks.executeTask).not.toHaveBeenCalled();
  expect(set.lastError).toBeUndefined();
});

test('run-task asks nothing and runs nothing in a window that is not trusted, and is kept as the last error', async () => {
  const { set } = featuresOf({ runTask });
  setTrusted(false);

  await set.handle(actionEvent({ kind: 'run-task', name: 'build' }));

  expect(window.showWarningMessage).not.toHaveBeenCalled();
  expect(tasks.executeTask).not.toHaveBeenCalled();
  expect(set.lastError).toEqual({ kind: 'run-task', message: 'this window is not trusted: it runs no task' });
});

test('run-task asks nothing for a name no task has, a name two tasks have, or no name', async () => {
  const { set } = featuresOf({ runTask });
  tasks.fetchTasks.mockResolvedValue([build, fakeTask('build', { commandLine: 'other' }, 'npm')]);

  await set.handle(actionEvent({ kind: 'run-task', name: 'missing' }));
  expect(set.lastError?.message).toBe('no task is named missing');
  await set.handle(actionEvent({ kind: 'run-task', name: 'build' }));
  expect(set.lastError?.message).toBe('2 tasks are named build');
  await set.handle(actionEvent({ kind: 'run-task' }));

  expect(window.showWarningMessage).not.toHaveBeenCalled();
  expect(tasks.executeTask).not.toHaveBeenCalled();
});

test('tasks lists the name and source of each task, and in a window that is not trusted lists none and does not ask for them', async () => {
  const { set, answers } = featuresOf({ taskList });

  await set.handle(queryEvent({ kind: 'tasks' }, 'q1'));
  setTrusted(false);
  tasks.fetchTasks.mockClear();
  await set.handle(queryEvent({ kind: 'tasks' }, 'q2'));

  expect(answers).toEqual([
    ['q1', { result: { tasks: [{ name: 'build', source: 'Workspace' }, { name: 'lint', source: 'npm' }], trusted: true } }],
    ['q2', { result: { tasks: [], trusted: false } }],
  ]);
  expect(tasks.fetchTasks).not.toHaveBeenCalled();
});
