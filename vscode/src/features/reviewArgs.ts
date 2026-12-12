/** Reads the args of the hands `review`, `lens`, `hint`, `hover` and `review-clear`. Each reader gives null for args that are not the shape of its hand, so that the hand does nothing. */
import type { HandArgs } from './feature';
import { fileOf, linesOf } from './handFields';

export type Severity = 'error' | 'warning' | 'info' | 'hint';

export interface ReviewItem {
  start: number;
  end: number;
  severity: Severity;
  message: string;
}

const SEVERITIES: readonly Severity[] = ['error', 'warning', 'info', 'hint'];

/** The items of `review`. One item that is not the shape of an item makes the whole hand null: a list is replaced whole or not at all. */
export function reviewItemsOf(args: HandArgs): ReviewItem[] | null {
  if (!Array.isArray(args.items)) {
    return null;
  }
  const items: ReviewItem[] = [];
  for (const item of args.items as unknown[]) {
    const read = isRecord(item) ? itemOf(item) : null;
    if (!read) {
      return null;
    }
    items.push(read);
  }
  return items;
}

export function lensOf(args: HandArgs): { file: string; line: number; text: string } | null {
  const file = fileOf(args);
  return file && isPosition(args.line) && typeof args.text === 'string' ? { file, line: args.line, text: args.text } : null;
}

export function hintOf(args: HandArgs): { file: string; line: number; column: number; text: string } | null {
  const file = fileOf(args);
  if (!file || !isPosition(args.line) || !isPosition(args.column) || typeof args.text !== 'string') {
    return null;
  }
  return { file, line: args.line, column: args.column, text: args.text };
}

export function hoverOf(args: HandArgs): { file: string; start: number; end: number; text: string } | null {
  const file = fileOf(args);
  const lines = linesOf(args);
  return file && lines && typeof args.text === 'string' ? { file, ...lines, text: args.text } : null;
}

/** What `review-clear` takes off: one file, every file (no `file`), or nothing when `file` is something else. */
export function clearTargetOf(args: HandArgs): { file: string } | 'all' | null {
  if (args.file === undefined || args.file === null) {
    return 'all';
  }
  const file = fileOf(args);
  return file ? { file } : null;
}

function itemOf(item: Record<string, unknown>): ReviewItem | null {
  const lines = linesOf(item);
  const severity = SEVERITIES.find((known) => known === item.severity);
  if (!lines || !severity || typeof item.message !== 'string') {
    return null;
  }
  return { ...lines, severity, message: item.message };
}

function isPosition(value: unknown): value is number {
  return Number.isInteger(value) && (value as number) >= 1;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
