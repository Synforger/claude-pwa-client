import { expect, test } from 'vitest';
import { commandText } from '../../src/features/taskCommand';

const task = (execution?: unknown) => ({ name: 'build', source: 'Workspace', execution });

test('a shell task shows its whole command line, or its command with every argument, quoted ones as they are', () => {
  expect(commandText(task({ commandLine: 'make -j8 && make test' }))).toBe('make -j8 && make test');
  expect(commandText(task({ command: 'make', args: ['-j8', { value: 'my target', quoting: 1 }] }))).toBe(
    'make -j8 my target',
  );
  expect(commandText(task({ command: { value: 'make all', quoting: 1 }, args: [] }))).toBe('make all');
});

test('a process task shows the process with its arguments', () => {
  expect(commandText(task({ process: '/usr/bin/node', args: ['build.js', '--ci'] }))).toBe('/usr/bin/node build.js --ci');
});

test('a task made of an extension’s own code says that it has no command line to show', () => {
  expect(commandText(task())).toContain('shows no command line');
});
