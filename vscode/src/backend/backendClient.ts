/** The requests one window makes to the backend: report its place, answer a query and say it is closing. */
import type { ReportedPlace } from '../place/place';

const REQUEST_TIMEOUT_MS = 5_000;
/** The editor gives an extension a few seconds to end; closing must fit in them. */
const CLOSE_TIMEOUT_MS = 2_000;

export class BackendClient {
  private readonly windowUrl: string;

  constructor(baseUrl: string, windowId: string) {
    const base = baseUrl.endsWith('/') ? baseUrl : `${baseUrl}/`;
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

  private async request(url: string, init: RequestInit): Promise<void> {
    const response = await fetch(url, init);
    // The body is read even though nothing in it is used, so that the connection is free for the next request.
    const body = await response.text();
    if (!response.ok) {
      throw new Error(`${init.method} ${url} answered ${response.status}: ${body.slice(0, 200)}`);
    }
  }
}
