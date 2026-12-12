/** The hands `note` and `note-clear`: a tab's note beside a line that the person can reply to, and taking them off. */
import * as vscode from 'vscode';
import type { Feature, FeatureHost, HandArgs } from './feature';
import { fileOf } from './handFields';
import { replyToNote, REPLY_COMMAND } from './noteReply';
import { Notes } from './notes';

export function noteLines(host: FeatureHost): Feature {
  const notes = new Notes();
  host.subscribe(
    notes,
    vscode.commands.registerCommand(REPLY_COMMAND, (reply: unknown) => replyToNote(host.backend, notes, reply)),
  );
  return {
    actions: {
      note: (args: HandArgs) => {
        const { id, line, text, tab } = args;
        const file = fileOf(args);
        if (file && typeof id === 'string' && id !== '' && Number.isInteger(line) && (line as number) >= 1 &&
          typeof text === 'string' && text !== '' && typeof tab === 'string' && tab !== '') {
          notes.put({ id, file, line: line as number, tab }, text);
        }
      },
      'note-clear': (args: HandArgs) => {
        // Only a hand that names no file clears them all: a file of another shape clears nothing.
        const file = fileOf(args);
        if (args.file === undefined || args.file === null) {
          notes.clear();
        } else if (file) {
          notes.clear(file);
        }
      },
    },
  };
}
