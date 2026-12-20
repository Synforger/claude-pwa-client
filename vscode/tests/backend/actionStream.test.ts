import { afterEach, expect, test, vi } from 'vitest';
import { ActionStream } from '../../src/backend/actionStream';
import { startBackend } from '../fakes/backend';

let stop: () => Promise<void> | void = () => {};
afterEach(() => stop());

test('a stream that ends is opened again, and the window is announced around every connection', async () => {
  const backend = await startBackend();
  const onAnnounce = vi.fn(async () => {});
  const onData = vi.fn();
  const onClose = vi.fn();
  const stream = new ActionStream(`${backend.url}/ide/windows/w1/actions`, {
    onAnnounce,
    onData,
    onOpen: () => {},
    onClose,
  });
  stop = async () => {
    stream.stop();
    await backend.stop();
  };

  stream.start();
  await vi.waitFor(() => expect(onAnnounce).toHaveBeenCalledTimes(2));
  backend.send({ type: 'ping' });
  await vi.waitFor(() => expect(onData).toHaveBeenCalledWith('{"type":"ping"}'));

  backend.streams[0]!.end();
  await vi.waitFor(() => expect(backend.streams).toHaveLength(2), { timeout: 2_500 });
  expect(onClose).toHaveBeenCalledWith('the stream ended');
  await vi.waitFor(() => expect(onAnnounce).toHaveBeenCalledTimes(4));

  backend.send({ type: 'ide-action', kind: 'clear', file: '/a' });
  await vi.waitFor(() => expect(onData).toHaveBeenLastCalledWith(expect.stringContaining('"clear"')));
});

test('a stream that is stopped is not opened again', async () => {
  const backend = await startBackend();
  stop = () => backend.stop();
  const onClose = vi.fn();
  const stream = new ActionStream(`${backend.url}/ide/windows/w1/actions`, {
    onAnnounce: async () => {},
    onData: () => {},
    onOpen: () => {},
    onClose,
  });

  stream.start();
  await vi.waitFor(() => expect(backend.streams).toHaveLength(1));
  stream.stop();
  await new Promise((resolve) => setTimeout(resolve, 1_200));

  expect(backend.streams).toHaveLength(1);
  expect(onClose).not.toHaveBeenCalled();
});
