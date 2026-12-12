/** What the tests of the features share: a set of features made from one feature, and the data of one event. */
import { vi } from 'vitest';
import type { FeatureFactory, QueryAnswer } from '../../src/features/feature';
import { FeatureSet } from '../../src/features/featureSet';

/** The data of one `ide-action` event, as the backend writes it: `kind`, and the rest of `fields` as its `args`. */
export function actionEvent({ kind, ...args }: { kind?: string } & Record<string, unknown>): string {
  return JSON.stringify({ type: 'ide-action', kind, args });
}

/** The data of one `ide-query` event, as the backend writes it. */
export function queryEvent({ kind, ...args }: { kind?: string } & Record<string, unknown>, id = 'q1'): string {
  return JSON.stringify({ type: 'ide-query', id, kind, args });
}

/** The features of one window made from `table`, with the disposables they keep, the log and the answers given. */
export function featuresOf(table: Record<string, FeatureFactory>) {
  const kept: { dispose: () => void }[] = [];
  const answers: [string, QueryAnswer][] = [];
  const log = vi.fn();
  const onFailure = vi.fn();
  const set = new FeatureSet(table, {
    host: { log, subscribe: (...parts) => kept.push(...parts) },
    answer: async (id, answer) => void answers.push([id, answer]),
    onFailure,
  });
  return { set, kept, answers, log, onFailure };
}
