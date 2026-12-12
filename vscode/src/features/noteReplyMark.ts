/** The first words of what the person's reply to a note says to the tab: which note it answers. Used by
 * `noteReply.ts`. */

/** The most characters of the file's name that the mark holds. */
const NAME_CHARS = 40;
/** The square brackets that close the mark early, and what is not text: the controls (newline among them) and the two
 * separators of lines. */
const NOT_IN_A_MARK = /[[\]\p{Cc}\u2028\u2029]/gu;

/** `[VS Code 注釈 <name>:<line> への返事]`, with the name of the file (not its path) cleaned and cut to 40 characters. */
export function replyMark(file: string, line: number): string {
  const name = file.split(/[\\/]/).pop() ?? '';
  const shown = Array.from(name.replace(NOT_IN_A_MARK, '')).slice(0, NAME_CHARS).join('');
  return `[VS Code 注釈 ${shown}:${line} への返事]`;
}
