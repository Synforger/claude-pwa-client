/** The lens, hint and hover texts tabs put on the lines of the files of this window. Written by `reviewMarks.ts`, read by the providers of `reviewProviders.ts`. */

export interface LensNote {
  line: number;
  text: string;
}

export interface HintNote {
  line: number;
  column: number;
  text: string;
}

export interface HoverNote {
  start: number;
  end: number;
  text: string;
}

export class ReviewNotes {
  private readonly lenses = new _NotesByFile<LensNote>();
  private readonly hints = new _NotesByFile<HintNote>();
  private readonly hovers = new _NotesByFile<HoverNote>();

  /** `onChange` is called after every change, so that the editor asks the providers again. */
  constructor(private readonly onChange: () => void) {}

  /** The lens of a line: the line's own lens is replaced. */
  putLens(path: string, note: LensNote): void {
    this.lenses.put(path, String(note.line), note);
    this.onChange();
  }

  /** The hint of a position: the position's own hint is replaced. */
  putHint(path: string, note: HintNote): void {
    this.hints.put(path, `${note.line}:${note.column}`, note);
    this.onChange();
  }

  /** The hover of a range of lines: the range's own hover is replaced. */
  putHover(path: string, note: HoverNote): void {
    this.hovers.put(path, `${note.start}-${note.end}`, note);
    this.onChange();
  }

  lensesOf(path: string): LensNote[] {
    return this.lenses.of(path);
  }

  hintsOf(path: string): HintNote[] {
    return this.hints.of(path);
  }

  hoversOf(path: string): HoverNote[] {
    return this.hovers.of(path);
  }

  /** Take every note off one file, or off every file when none is named. */
  clear(path?: string): void {
    for (const notes of [this.lenses, this.hints, this.hovers]) {
      notes.clear(path);
    }
    this.onChange();
  }
}

/** The notes of one kind, by file and then by the place a note takes: a second note of a place takes the first's. */
class _NotesByFile<Note> {
  private readonly files = new Map<string, Map<string, Note>>();

  put(path: string, place: string, note: Note): void {
    const file = this.files.get(path) ?? new Map<string, Note>();
    file.set(place, note);
    this.files.set(path, file);
  }

  of(path: string): Note[] {
    return [...(this.files.get(path)?.values() ?? [])];
  }

  clear(path?: string): void {
    if (path === undefined) {
      this.files.clear();
    } else {
      this.files.delete(path);
    }
  }
}
