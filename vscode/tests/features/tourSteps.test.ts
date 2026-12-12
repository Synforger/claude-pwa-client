import { beforeEach, expect, test, vi } from 'vitest';
import { tourSteps } from '../../src/features/tourSteps';
import { commands, registeredCommands, window } from '../fakes/vscode';
import { actionEvent as event, featuresOf } from './support';

beforeEach(() => vi.clearAllMocks());

type Step = { file: string; line: number; text: string };

function tree() {
  const [id, options] = window.createTreeView.mock.calls.at(-1)!;
  const provider = options.treeDataProvider as {
    getChildren: () => Step[];
    getTreeItem: (step: Step) => { label: string; description: string; tooltip: string; command: { command: string; arguments: unknown[] } };
  };
  return { id, provider, view: window.createTreeView.mock.results.at(-1)!.value };
}

const TOUR = {
  kind: 'tour',
  title: 'How a message gets here',
  steps: [
    { file: '/work/app/send.py', line: 12, text: 'It starts here' },
    { file: '/work/app/queue.py', line: 40, text: 'and waits in the queue' },
  ],
};

test('a tour shows its steps in order as a tree under its title, and shows the view', async () => {
  const { set } = featuresOf({ tourSteps });
  const { id, provider, view } = tree();

  await set.handle(event(TOUR));

  expect(id).toBe('claudePwaClient.tour');
  expect(view.title).toBe('How a message gets here');
  expect(provider.getChildren().map((step) => provider.getTreeItem(step))).toMatchObject([
    { label: '1. It starts here', description: 'send.py:12', tooltip: '/work/app/send.py:12' },
    { label: '2. and waits in the queue', description: 'queue.py:40', tooltip: '/work/app/queue.py:40' },
  ]);
  expect(commands.executeCommand).toHaveBeenLastCalledWith('setContext', 'claudePwaClient.hasTour', true);
});

test('a step opens its file at its line when it is clicked', async () => {
  const { set } = featuresOf({ tourSteps });
  const { provider } = tree();
  await set.handle(event(TOUR));
  const { command, arguments: args } = provider.getTreeItem(provider.getChildren()[1]!).command;

  await registeredCommands.get(command)!(...args);

  expect(window.showTextDocument).toHaveBeenCalledWith(
    expect.objectContaining({ fsPath: '/work/app/queue.py' }),
    { selection: expect.objectContaining({ startLine: 39, endLine: 39 }) },
  );
});

test('a tour with no steps takes the tour away and hides the view, and a new tour replaces the one before', async () => {
  const { set } = featuresOf({ tourSteps });
  const { provider } = tree();
  await set.handle(event(TOUR));

  await set.handle(event({ kind: 'tour', title: 'Another', steps: [{ file: '/work/a.py', line: 1, text: 'only' }] }));
  expect(provider.getChildren()).toHaveLength(1);

  await set.handle(event({ kind: 'tour', title: '', steps: [] }));
  expect(provider.getChildren()).toEqual([]);
  expect(commands.executeCommand).toHaveBeenLastCalledWith('setContext', 'claudePwaClient.hasTour', false);
});

test('a step that is not a file, a line from 1 and a text is passed over, and a hand without steps changes nothing', async () => {
  const { set } = featuresOf({ tourSteps });
  const { provider } = tree();

  await set.handle(
    event({ kind: 'tour', title: 't', steps: [{ file: '/work/a.py', line: 0, text: 'x' }, { file: '/work/a.py', line: 2 }, null, { file: '/work/ok.py', line: 2, text: 'ok' }] }),
  );
  expect(provider.getChildren()).toEqual([{ file: '/work/ok.py', line: 2, text: 'ok' }]);

  await set.handle(event({ kind: 'tour', title: 't' }));
  expect(provider.getChildren()).toHaveLength(1);
});

test('the command that opens a step takes nothing that is not a file and a line', async () => {
  featuresOf({ tourSteps });

  await registeredCommands.get('claudePwaClient.tour.openStep')!('/work/a.py', 0);
  await registeredCommands.get('claudePwaClient.tour.openStep')!(undefined, 3);

  expect(window.showTextDocument).not.toHaveBeenCalled();
});
