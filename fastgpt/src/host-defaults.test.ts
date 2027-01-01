import { afterEach, expect, test, vi } from 'vitest';
import plugin from '../index.ts';

afterEach(() => vi.unstubAllGlobals());

test('host invocation sends declared defaults and preserves explicit values', async () => {
  const fetch = vi.fn().mockImplementation(async () => Response.json({ task_id: 'task-1', status: 'pending' }));
  vi.stubGlobal('fetch', fetch);
  const generate = plugin.getToolHandler('generate');
  expect(generate).toBeDefined();
  const context = { secrets: { apiKey: 'fixture-key' } } as Parameters<NonNullable<typeof generate>['handler']>[1];

  // The host passes raw input to handler without injecting schema defaults.
  await generate!.handler({ prompt: 'A short melody' } as never, context);
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toMatchObject({
    prompt: 'A short melody', model: 'chirp-v6', instrumental: true, duration: 10
  });
  await generate!.handler({ prompt: 'A vocal song', model: 'chirp-v5', instrumental: false, duration: 30 }, context);
  expect(JSON.parse(fetch.mock.calls[1][1].body)).toMatchObject({
    prompt: 'A vocal song', model: 'chirp-v5', instrumental: false, duration: 30
  });
});

test('host invocation rejects an invalid duration before making a request', async () => {
  const fetch = vi.fn();
  vi.stubGlobal('fetch', fetch);
  const generate = plugin.getToolHandler('generate');
  const context = { secrets: { apiKey: 'fixture-key' } } as Parameters<NonNullable<typeof generate>['handler']>[1];
  await expect(generate!.handler({ prompt: 'A melody', duration: 9 } as never, context)).rejects.toThrow();
  expect(fetch).not.toHaveBeenCalled();
});
