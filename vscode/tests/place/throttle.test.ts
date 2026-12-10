import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { Throttle } from '../../src/place/throttle';

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

test('a burst of changes makes one call, 300 ms after the first, that sees the latest state', () => {
  let line = 0;
  const sent: number[] = [];
  const throttle = new Throttle(() => sent.push(line), 300);

  for (line = 1; line <= 5; line += 1) {
    throttle.request();
    vi.advanceTimersByTime(50);
  }
  line = 9;
  vi.advanceTimersByTime(49);
  expect(sent).toEqual([]);
  vi.advanceTimersByTime(1);
  expect(sent).toEqual([9]);
});

test('changes that never stop still make a call every 300 ms', () => {
  const callback = vi.fn();
  const throttle = new Throttle(callback, 300);

  for (let elapsed = 0; elapsed < 900; elapsed += 100) {
    throttle.request();
    vi.advanceTimersByTime(100);
  }

  expect(callback).toHaveBeenCalledTimes(3);
});
