/** Reads the fields a hand carries, for the features that take them. Lines are counted from 1. */
import type { LineRange } from '../place/place';
import type { HandArgs } from './feature';

/** The absolute path a hand names; null when it names none. */
export function fileOf(args: HandArgs): string | null {
  return typeof args.file === 'string' && args.file !== '' ? args.file : null;
}

/** A range of lines counted from 1. Without an end it is the one line at the start. */
export function linesOf(args: HandArgs): LineRange | null {
  if (!isLine(args.start)) {
    return null;
  }
  return { start: args.start, end: isLine(args.end) && args.end > args.start ? args.end : args.start };
}

function isLine(value: unknown): value is number {
  return Number.isInteger(value) && (value as number) >= 1;
}
