/**
 * The features of one window, and the routing of what the backend streams to them: an `ide-action` goes to the feature
 * that takes its `kind` and an `ide-query` is answered by the feature that takes its `kind`. Made by `extension.ts`.
 */
import type { Feature, FeatureFactory, FeatureHost, HandData, QueryAnswer } from './feature';

/** Longest message of an error a query is answered with; the backend cuts it again for the tab. */
const FAILURE_MESSAGE_CHARS = 200;

export interface FeatureSetOptions {
  host: FeatureHost;
  /** Gives the backend the answer of the query `id`. */
  answer: (id: string, answer: QueryAnswer) => Promise<void>;
}

export class FeatureSet {
  private readonly actions = new Map<string, NonNullable<Feature['actions']>[string]>();
  private readonly queries = new Map<string, NonNullable<Feature['queries']>[string]>();

  constructor(
    table: Readonly<Record<string, FeatureFactory>>,
    private readonly options: FeatureSetOptions,
  ) {
    for (const [name, make] of Object.entries(table)) {
      const feature = make(options.host);
      this.take(name, 'action', this.actions, feature.actions);
      this.take(name, 'query', this.queries, feature.queries);
    }
  }

  /** Carries out what one event of the stream asks. Never rejects: a hand that fails is written to the log. */
  async handle(data: string): Promise<void> {
    const hand = parse(data);
    if (!hand || typeof hand.kind !== 'string') {
      return;
    }
    // A kind no feature takes is dropped for an action (a newer backend than this extension) and told for a query.
    if (hand.type === 'ide-action') {
      await this.runAction(hand.kind, hand);
    } else if (hand.type === 'ide-query' && typeof hand.id === 'string') {
      await this.runQuery(hand.id, hand.kind, hand);
    }
  }

  private async runAction(kind: string, hand: HandData): Promise<void> {
    try {
      await this.actions.get(kind)?.(hand);
    } catch (error) {
      const file = typeof hand.file === 'string' ? ` ${hand.file}` : '';
      this.options.host.log(`could not ${kind}${file}: ${String(error)}`);
    }
  }

  private async runQuery(id: string, kind: string, hand: HandData): Promise<void> {
    const answer = await this.answerOf(kind, hand);
    try {
      await this.options.answer(id, answer);
    } catch (error) {
      this.options.host.log(`could not answer ${kind}: ${String(error)}`);
    }
  }

  private async answerOf(kind: string, hand: HandData): Promise<QueryAnswer> {
    const query = this.queries.get(kind);
    if (!query) {
      return { error: 'unsupported', message: `this extension does not take ${kind}` };
    }
    try {
      return { result: await query(hand) };
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      return { error: 'failed', message: message.slice(0, FAILURE_MESSAGE_CHARS) };
    }
  }

  private take<Handler>(
    name: string,
    flow: string,
    taken: Map<string, Handler>,
    hands: Readonly<Record<string, Handler>> | undefined,
  ): void {
    for (const [kind, handler] of Object.entries(hands ?? {})) {
      if (taken.has(kind)) {
        throw new Error(`${name}: the ${flow} ${kind} is taken by another feature`);
      }
      taken.set(kind, handler);
    }
  }
}

function parse(data: string): Record<string, unknown> | null {
  try {
    const value: unknown = JSON.parse(data);
    return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}
