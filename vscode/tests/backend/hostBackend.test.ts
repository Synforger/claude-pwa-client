import { afterAll, beforeAll, beforeEach, expect, test } from 'vitest';
import { BackendClient } from '../../src/backend/backendClient';
import { startBackend } from '../fakes/backend';

let backend: Awaited<ReturnType<typeof startBackend>>;
let client: BackendClient;
beforeAll(async () => {
  backend = await startBackend();
  client = new BackendClient(backend.url, 'win-1');
});
afterAll(() => backend.stop());
beforeEach(() => {
  backend.requests.length = 0;
  backend.headers.length = 0;
  backend.replies.length = 0;
});

test('the talker is asked of the backend each time, and no tab is null', async () => {
  backend.replies.push({ path: /talker$/, body: { sid: 'ses_x', name: 'the tab' } });
  expect(await client.talker()).toEqual({ sid: 'ses_x', name: 'the tab' });
  backend.replies[0]!.body = { sid: null };
  expect(await client.talker()).toBeNull();
  expect(backend.requests.map((request) => `${request.method} ${request.path}`)).toEqual([
    'GET /ide/windows/win-1/talker',
    'GET /ide/windows/win-1/talker',
  ]);
});

test('a message is sent as typed text under a new key each time, with the window only when asked', async () => {
  expect(await client.send('ses_x', 'why?', { ideWindow: true })).toEqual({ status: 'sent' });
  expect(await client.send('ses_x', 'again', { ideWindow: false })).toEqual({ status: 'sent' });

  expect(backend.requests.map((request) => request.body)).toEqual([
    { text: 'why?', enter: true, ide_window: 'win-1' },
    { text: 'again', enter: true },
  ]);
  expect(backend.requests[0]!.path).toBe('/pty/ses_x/send');
  const keys = backend.headers.map((header) => header['idempotency-key']);
  expect(new Set(keys).size).toBe(2);
  // The ledger of the doors lists this program by this name, so the backend does not tell the operator of the send.
  expect(backend.headers.map((header) => header['x-cpc-program'])).toEqual(['vscode', 'vscode']);
});

test('a held message is held, and a refusal or an unreachable backend is a failure with its words', async () => {
  backend.replies.push({ path: /send$/, body: { ok: true, held: 'window' } });
  expect(await client.send('ses_x', 'a', { ideWindow: true })).toEqual({ status: 'held' });

  backend.replies[0] = { path: /send$/, body: { ok: false, reason: 'no such tab' } };
  expect(await client.send('ses_x', 'a', { ideWindow: true })).toEqual({ status: 'failed', message: 'no such tab' });

  backend.replies[0] = { path: /send$/, status: 404, body: { detail: 'gone' } };
  expect(await client.send('ses_x', 'a', { ideWindow: true })).toMatchObject({
    status: 'failed',
    message: expect.stringContaining('answered 404'),
  });

  const down = new BackendClient('http://127.0.0.1:1', 'win-1');
  expect(await down.send('ses_x', 'a', { ideWindow: true })).toMatchObject({ status: 'failed' });
});
