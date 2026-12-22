/** The requests one window makes to the backend: report its place, answer a query, say it is closing, ask who it talks
 * to and send what the person typed. */
import { randomUUID } from 'node:crypto';
import type { ReportedPlace } from '../place/place';
import type { HostBackend, SendOptions, SendOutcome, TalkingTab } from './hostBackend';

const REQUEST_TIMEOUT_MS = 5_000;
/** The editor gives an extension a few seconds to end; closing must fit in them. */
const CLOSE_TIMEOUT_MS = 2_000;

/** The header that names this program to the backend, and its name there: a program the ledger of the doors lists
 * (`programs` in `contracts/schema/http-endpoints.yaml`) is not told to the operator when it sends. */
const PROGRAM_HEADER = 'X-Cpc-Program';
const PROGRAM_NAME = 'vscode';

/** Longest message of a failed send that is passed on. */
const FAILURE_MESSAGE_CHARS = 200;

export class BackendClient implements HostBackend {
  private readonly base: string;
  private readonly windowUrl: string;

  constructor(
    baseUrl: string,
    private readonly windowId: string,
  ) {
    const base = baseUrl.endsWith('/') ? baseUrl : `${baseUrl}/`;
    this.base = base;
    this.windowUrl = new URL(`ide/windows/${encodeURIComponent(windowId)}`, base).href;
  }

  /** Where the backend streams what tabs ask this window to do. */
  get actionsUrl(): string {
    return `${this.windowUrl}/actions`;
  }

  /** Gives the backend what the window answers to the query `id`. */
  async answer(id: string, answer: unknown): Promise<void> {
    await this.request(`${this.windowUrl}/answers/${encodeURIComponent(id)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(answer),
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  }

  async savePlace(place: ReportedPlace): Promise<void> {
    await this.request(`${this.windowUrl}/place`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(place),
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  }

  async close(): Promise<void> {
    await this.request(this.windowUrl, { method: 'DELETE', signal: AbortSignal.timeout(CLOSE_TIMEOUT_MS) });
  }

  talker = async (): Promise<TalkingTab | null> => {
    const url = `${this.windowUrl}/talker`;
    const body = parse(await this.request(url, { signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) }));
    return typeof body.sid === 'string' ? { sid: body.sid, name: typeof body.name === 'string' ? body.name : '' } : null;
  };

  send = async (sid: string, text: string, options: SendOptions): Promise<SendOutcome> => {
    try {
      const body = parse(
        await this.request(new URL(`pty/${encodeURIComponent(sid)}/send`, this.base).href, {
          method: 'POST',
          // One key for each message and no second try: a message the person typed is typed once.
          headers: { 'Content-Type': 'application/json', 'Idempotency-Key': randomUUID(), [PROGRAM_HEADER]: PROGRAM_NAME },
          body: JSON.stringify({ text, enter: true, ...(options.ideWindow ? { ide_window: this.windowId } : {}) }),
          signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
        }),
      );
      if (body.ok !== true) {
        return { status: 'failed', message: cut(String(body.reason ?? 'the backend did not take the message')) };
      }
      return body.held ? { status: 'held' } : { status: 'sent' };
    } catch (error) {
      return { status: 'failed', message: cut(error instanceof Error ? error.message : String(error)) };
    }
  };

  private async request(url: string, init: RequestInit): Promise<string> {
    const response = await fetch(url, init);
    // The body is read even though nothing in it is used, so that the connection is free for the next request.
    const body = await response.text();
    if (!response.ok) {
      throw new Error(`${init.method ?? 'GET'} ${url} answered ${response.status}: ${body.slice(0, 200)}`);
    }
    return body;
  }
}

function cut(message: string): string {
  return message.slice(0, FAILURE_MESSAGE_CHARS);
}

function parse(body: string): Record<string, unknown> {
  try {
    const value: unknown = JSON.parse(body);
    return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}
