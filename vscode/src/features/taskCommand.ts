/** What a task runs, as the person reads it in the confirmation before it runs. A pure reading of its execution. */

/** The parts of a task of the editor this reads: its name, where it came from and what it executes. */
export interface TaskLike {
  readonly name: string;
  readonly source: string;
  readonly execution?: unknown;
}

type Quoted = string | { value: string };

function text(part: unknown): string {
  const value = (part as Quoted | undefined) ?? '';
  return typeof value === 'string' ? value : value.value;
}

/** The whole command line of the task: a shell task's line, or its command with its arguments, or a process with its
 * arguments. A task made of code of the extension that offers it has no command line to show. */
export function commandText(task: TaskLike): string {
  const execution = (task.execution ?? {}) as { commandLine?: unknown; command?: unknown; process?: unknown; args?: unknown };
  const args = Array.isArray(execution.args) ? execution.args.map(text) : [];
  if (typeof execution.commandLine === 'string') {
    return execution.commandLine;
  }
  const program = execution.command ?? execution.process;
  if (program === undefined) {
    return '(code of the extension "' + task.source + '": it shows no command line)';
  }
  return [text(program), ...args].join(' ');
}
