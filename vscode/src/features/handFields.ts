/** Reads the fields a hand carries, for the features that take them. Lines are counted from 1. */
import type { LineRange } from '../place/place';
import type { HandData } from './feature';

/** The absolute path a hand names; null when it names none. */
export function fileOf(hand: HandData): string | null {
  return typeof hand.file === 'string' && hand.file !== '' ? hand.file : null;
}

/** A range of lines counted from 1. Without an end it is the one line at the start. */
export function linesOf(hand: HandData): LineRange | null {
  if (!isLine(hand.start)) {
    return null;
  }
  return { start: hand.start, end: isLine(hand.end) && hand.end > hand.start ? hand.end : hand.start };
}

function isLine(value: unknown): value is number {
  return Number.isInteger(value) && (value as number) >= 1;
}
