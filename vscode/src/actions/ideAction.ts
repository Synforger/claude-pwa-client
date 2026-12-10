/** What a tab asks a window to do, read from the data of one event of the stream. */
import type { LineRange } from '../place/place';

export type MarkColor = 'info' | 'warn' | 'ok';

export const MARK_COLORS: readonly MarkColor[] = ['info', 'warn', 'ok'];

export type IdeAction =
  | { kind: 'open'; file: string; lines: LineRange | null }
  | { kind: 'mark'; file: string; lines: LineRange; color: MarkColor }
  | { kind: 'clear'; file: string };

/** Null for what asks nothing of the window (the ping) and for what cannot be carried out. */
export function parseIdeAction(data: string): IdeAction | null {
  let event: unknown;
  try {
    event = JSON.parse(data);
  } catch {
    return null;
  }
  if (typeof event !== 'object' || event === null) {
    return null;
  }
  const { kind, file, start, end, color } = event as Record<string, unknown>;
  if (typeof file !== 'string' || file === '') {
    return null;
  }
  const lines = linesFrom(start, end);
  if (kind === 'open') {
    return { kind, file, lines };
  }
  if (kind === 'mark' && lines) {
    return { kind, file, lines, color: MARK_COLORS.find((known) => known === color) ?? 'info' };
  }
  if (kind === 'clear') {
    return { kind, file };
  }
  return null;
}

/** A range of lines counted from 1. Without an end it is the one line at the start. */
function linesFrom(start: unknown, end: unknown): LineRange | null {
  if (!isLine(start)) {
    return null;
  }
  return { start, end: isLine(end) && end > start ? end : start };
}

function isLine(value: unknown): value is number {
  return Number.isInteger(value) && (value as number) >= 1;
}
