/** A backend on a free port of this computer that records what it is asked and holds the action streams open. */
import { createServer, type IncomingHttpHeaders, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';

export interface Request {
  method: string;
  path: string;
  body: unknown;
}

export async function startBackend() {
  const requests: Request[] = [];
  /** The headers of each request, in the order of `requests`. */
  const headers: IncomingHttpHeaders[] = [];
  /** What a path is answered with instead of `{"ok":true}`: the first row whose `path` matches. */
  const replies: { path: RegExp; status?: number; body: object }[] = [];
  const streams: ServerResponse[] = [];

  const server = createServer((request, response) => {
    let body = '';
    request.on('data', (chunk) => (body += chunk));
    request.on('end', () => {
      requests.push({ method: request.method!, path: request.url!, body: body ? JSON.parse(body) : null });
      headers.push(request.headers);
      const reply = replies.find((row) => row.path.test(request.url!));
      if (request.url!.endsWith('/actions')) {
        response.writeHead(200, { 'Content-Type': 'text/event-stream' });
        response.flushHeaders();
        streams.push(response);
      } else {
        response.writeHead(reply?.status ?? 200);
        response.end(JSON.stringify(reply?.body ?? { ok: true }));
      }
    });
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));

  return {
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`,
    requests,
    headers,
    replies,
    streams,
    /** Send one event on the newest stream, as the backend writes them. */
    send: (event: object) => streams.at(-1)!.write(`data: ${JSON.stringify(event)}\n\n`),
    stop: () =>
      new Promise<void>((resolve) => {
        server.closeAllConnections();
        server.close(() => resolve());
      }),
  };
}
