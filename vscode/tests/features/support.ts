/** What the tests of the features share: a set of features made from one feature, and the data of one event. */
import { vi } from 'vitest';
import type { FeatureFactory, QueryAnswer } from '../../src/features/feature';
import { FeatureSet } from '../../src/features/featureSet';

/** The data of one `ide-action` event, as the backend writes it. */
export const actionEvent = (fields: object): string => JSON.stringify({ type: 'ide-action', ...fields });

/** The data of one `ide-query` event, as the backend writes it. */
export const queryEvent = (fields: object): string => JSON.stringify({ type: 'ide-query', id: 'q1', ...fields });

/** The features of one window made from `table`, with the disposables they keep, the log and the answers given. */
export function featuresOf(table: Record<string, FeatureFactory>) {
  const kept: { dispose: () => void }[] = [];
  const answers: [string, QueryAnswer][] = [];
  const log = vi.fn();
  const set = new FeatureSet(table, {
    host: { log, subscribe: (...parts) => kept.push(...parts) },
    answer: async (id, answer) => void answers.push([id, answer]),
  });
  return { set, kept, answers, log };
}
