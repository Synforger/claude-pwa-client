/** The notes tabs have put beside lines of this window's files, as threads of the editor's Comments, where the person
 * can reply. A note is plain text; its place is its `id`, so a note put at the same place replaces the one there. */
import * as vscode from 'vscode';
import { lineRange } from './lineRange';

export const CONTROLLER_ID = 'claudePwaClient.notes';
const AUTHOR_TAB = 'Tab';
const AUTHOR_PERSON = 'You';

/** What a note keeps besides what its thread shows: its place, and the tab that wrote it, where its reply goes. */
export interface Note {
  id: string;
  file: string;
  line: number;
  tab: string;
}

export class Notes {
  private readonly controller = vscode.comments.createCommentController(CONTROLLER_ID, 'Notes of tabs');
  private readonly threads = new Map<string, { thread: vscode.CommentThread; note: Note }>();

  /** Shows `text` beside the line of the note, in place of the note that was there. */
  put(note: Note, text: string): void {
    this.threads.get(note.id)?.thread.dispose();
    const range = lineRange({ start: note.line, end: note.line });
    const first = this.comment(text, AUTHOR_TAB);
    const thread = this.controller.createCommentThread(vscode.Uri.file(note.file), range, [first]);
    thread.label = 'Note of a tab';
    thread.collapsibleState = vscode.CommentThreadCollapsibleState.Expanded;
    this.threads.set(note.id, { thread, note });
  }

  /** Takes the notes off one file, or off every file when none is named. */
  clear(file?: string): void {
    const path = file === undefined ? undefined : vscode.Uri.file(file).fsPath;
    for (const [id, { thread, note }] of this.threads) {
      if (path === undefined || vscode.Uri.file(note.file).fsPath === path) {
        thread.dispose();
        this.threads.delete(id);
      }
    }
  }

  /** The note a thread shows; undefined for anything that is not a thread of this window's notes. */
  noteOf(thread: unknown): Note | undefined {
    return [...this.threads.values()].find((kept) => kept.thread === thread)?.note;
  }

  /** Adds the person's reply to the thread, after it was sent. */
  addReply(thread: vscode.CommentThread, text: string): void {
    thread.comments = [...thread.comments, this.comment(text, AUTHOR_PERSON)];
  }

  dispose(): void {
    this.clear();
    this.controller.dispose();
  }

  private comment(text: string, author: string): vscode.Comment {
    return { body: text, mode: vscode.CommentMode.Preview, author: { name: author } };
  }
}
