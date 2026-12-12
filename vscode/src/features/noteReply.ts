/**
 * The person's reply to a note: what the reply button of a note's thread does. The words go to the tab that wrote the
 * note, headed by the mark of the note, and the thread shows them once they are sent. Called by `noteLines.ts`.
 */
import * as vscode from 'vscode';
import type { HostBackend } from '../backend/hostBackend';
import { replyMark } from './noteReplyMark';
import type { Notes } from './notes';

export const REPLY_COMMAND = 'claudePwaClient.replyToNote';

const SENT = 'Sent to the tab.';
const HELD = 'The tab is waiting for your answer in a window of the client. Your reply is kept and goes in after it.';

/**
 * Sends what the person typed in the reply box. The button gives the thread and the typed text; a thread that is not one
 * of the notes, or no words, send nothing. A failure is shown and rejected, which is what keeps the typed words in the
 * box (the editor empties it only after the command went well).
 */
export async function replyToNote(backend: HostBackend, notes: Notes, reply: unknown): Promise<void> {
  const { thread, text } = (reply ?? {}) as { thread?: vscode.CommentThread; text?: unknown };
  const note = notes.noteOf(thread);
  const words = typeof text === 'string' ? text.trim() : '';
  if (!thread || !note || words === '') {
    throw new vscode.CancellationError();
  }
  const outcome = await backend.send(note.tab, `${replyMark(note.file, note.line)} ${words}`, { ideWindow: false });
  if (outcome.status === 'failed') {
    void vscode.window.showErrorMessage(`Could not send your reply: ${outcome.message}`);
    throw new vscode.CancellationError();
  }
  notes.addReply(thread, words);
  void vscode.window.showInformationMessage(outcome.status === 'held' ? HELD : SENT);
}
