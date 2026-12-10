/** A backend on a free port of this computer that records what it is asked and holds the action streams open. */
import { createServer, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';

export interface Request {
  method: string;
  path: string;
  body: unknown;
}

export async function startBackend() {
  const requests: Request[] = [];
  const streams: ServerResponse[] = [];

  const server = createServer((request, response) => {
    let body = '';
    request.on('data', (chunk) => (body += chunk));
    request.on('end', () => {
      requests.push({ method: request.method!, path: request.url!, body: body ? JSON.parse(body) : null });
      if (request.url!.endsWith('/actions')) {
        response.writeHead(200, { 'Content-Type': 'text/event-stream' });
        response.flushHeaders();
        streams.push(response);
      } else {
        response.end('{"ok":true}');
      }
    });
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));

  return {
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`,
    requests,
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
