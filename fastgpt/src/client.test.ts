import { afterEach, expect, test, vi } from 'vitest';
import { extractVocalClip, generateLyrics, normalizeTask, optimizeStyle, retrieveTask, submitGeneration, retrieveTasks } from './client.js';

afterEach(() => vi.unstubAllGlobals());

test('submits one generation to the fixed service endpoint', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ task_id: 'task-1', status: 'pending' }), { status: 200 }));
  vi.stubGlobal('fetch', fetch);
  const result = await submitGeneration({"prompt": "A short gentle instrumental piano melody for a sunrise, no vocals.", "model": "chirp-v6.1-wild", "instrumental": true, "duration": 10}, 'test-key');
  expect(result).toMatchObject({ taskId: 'task-1', status: 'pending', success: false });
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe('https://api.acedata.cloud/suno/audios');
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toMatchObject({"prompt": "A short gentle instrumental piano melody for a sunrise, no vocals.", "model": "chirp-v6.1-wild", "instrumental": true, "duration": 10, "action": "generate", "custom": false});
});

test('retrieves the same task and its terminal media URL without generating', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({
    id: 'task-1', finished_at: 123,
    response: { success: true, data: [{ audio_url: 'https://cdn.example/result.mp3' }], cost: { amount: 0.099 } }
  }), { status: 200 }));
  vi.stubGlobal('fetch', fetch);
  const result = await retrieveTask('task-1', 'test-key');
  expect(result).toMatchObject({ taskId: 'task-1', status: 'succeeded', success: true, costCredits: 0.099 });
  expect(result.mediaUrls).toEqual(['https://cdn.example/result.mp3']);
  expect(fetch.mock.calls[0][0]).toBe('https://api.acedata.cloud/suno/tasks');
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ action: 'retrieve', id: 'task-1' });
});

test('unfinished task is pending even when a partial response exists', () => {
  expect(normalizeTask({ id: 'task-1', finished_at: null, response: { success: true } }).status).toBe('pending');
});

test('HTTP errors and validation never expose secrets', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { message: 'private upstream secret' } }), { status: 403 })));
  await expect(retrieveTask('task-1', 'private-key')).rejects.toThrow('HTTP 403');
  await expect(retrieveTask('task-1', 'Bearer private-key')).rejects.toThrow('without the Bearer prefix');
});

test('pending envelope remains pending even with nested success and media', () => {
  const task = normalizeTask({
    task_id: 'task-pending', status: 'processing',
    response: { success: true, data: [{ url: 'https://cdn.example/partial.png' }] }
  });
  expect(task.status).toBe('pending');
  expect(task.success).toBe(false);
  expect(task.mediaUrls).toEqual([]);
});

test('explicit nested failure takes precedence over an unfinished timestamp', () => {
  const task = normalizeTask({
    task_id: 'task-failed', finished_at: null,
    response: { status: 'failed', error: { message: 'private upstream' } }
  });
  expect(task.status).toBe('failed');
  expect(task.success).toBe(false);
  expect(task.mediaUrls).toEqual([]);
});

test('outer pending status wins over nested failure details', () => {
  const task = normalizeTask({
    task_id: 'task-pending-error', status: 'processing', finished_at: null,
    response: { success: false, error: { message: 'partial failure' } }
  });
  expect(task.status).toBe('pending');
  expect(task.success).toBe(false);
});

test('nested task state remains pending despite a partial media URL', () => {
  const task = normalizeTask({
    task: { id: 'task-nested', state: 'queued' },
    response: { data: [{ url: 'https://cdn.example/partial.png' }] }
  });
  expect(task.status).toBe('pending');
  expect(task.mediaUrls).toEqual([]);
});

test('completed task extracts media from a JSON-string response', () => {
  const task = normalizeTask({
    id: 'task-complete', finished_at: 123,
    response: JSON.stringify({ success: true, data: [{ url: 'https://cdn.example/final.mp3' }] })
  });
  expect(task.status).toBe('succeeded');
  expect(task.mediaUrls).toEqual(['https://cdn.example/final.mp3']);
});

test('batch retrieval sends one read-only query and keeps per-task status', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [
    { id: 'task-1', finished_at: 123, response: { success: true, data: [{ url: 'https://cdn.example/final.mp3' }] } },
    { id: 'task-2', status: 'processing', finished_at: null }
  ] }), { status: 200 }));
  vi.stubGlobal('fetch', fetch);
  const result = await retrieveTasks(['task-1', 'task-2'], 'test-key');
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe('https://api.acedata.cloud/suno/tasks');
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ action: 'retrieve_batch', ids: ['task-1', 'task-2'] });
  expect(result).toMatchObject({ status: 'pending', success: false, taskIds: ['task-1', 'task-2'] });
  expect(result.items.map((item) => item.status)).toEqual(['succeeded', 'pending']);
  expect(result.mediaUrls).toEqual([]);
});

test('style and lyric requests follow their distinct synchronous contracts', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(Response.json({ task_id: 'style', success: true, data: { upsampled_tags: 'warm piano' } }))
    .mockResolvedValueOnce(Response.json({
      task_id: 'lyric', success: true, finished_at: 2,
      data: [
        { title: 'Dawn', text: 'Here comes the sun', tags: ['ballad'], status: 'complete' },
        { title: 'Preview', text: 'unfinished preview', status: 'running' },
      ],
    }));
  vi.stubGlobal('fetch', fetchMock);
  const style = await optimizeStyle('piano', 'fixture-key');
  expect(style).toMatchObject({ status: 'succeeded', taskId: 'style', upsampledTags: 'warm piano', mediaUrls: [] });
  const lyrics = await generateLyrics('sunrise', 'remi-v1', 'fixture-key');
  expect(lyrics).toMatchObject({
    status: 'succeeded', taskId: 'lyric', mediaUrls: [],
    lyrics: [{ title: 'Dawn', text: 'Here comes the sun', tags: ['ballad'] }],
  });
  expect(fetchMock.mock.calls.map(([url, init]) => [url, JSON.parse(init.body)])).toEqual([
    ['https://api.acedata.cloud/suno/style', { prompt: 'piano' }],
    ['https://api.acedata.cloud/suno/lyrics', { prompt: 'sunrise', model: 'remi-v1' }],
  ]);
});

test('a success flag or unrelated audio cannot replace the expected style text', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
    task_id: 'style-empty', success: true, data: [{ file_url: 'https://cdn.example/irrelevant.wav' }],
  })));
  expect(await optimizeStyle('music', 'fixture-key')).toMatchObject({
    taskId: 'style-empty', status: 'failed', success: false, mediaUrls: [], errorCode: 'missing_result',
  });
});

test('VOX submits only once and returns an independently retrievable task ID', async () => {
  const fetchMock = vi.fn().mockResolvedValue(Response.json({ task_id: 'vox-task', success: true }));
  vi.stubGlobal('fetch', fetchMock);
  expect(await extractVocalClip({ audioId: 'song-1', start: 2.5, end: 8.25 }, 'fixture-key'))
    .toMatchObject({ taskId: 'vox-task', status: 'pending', success: false });
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(fetchMock.mock.calls[0][0]).toBe('https://api.acedata.cloud/suno/vox');
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
    audio_id: 'song-1', vocal_start: 2.5, vocal_end: 8.25, async: true,
  });
  await expect(extractVocalClip({ audioId: 'song-1', start: 0, end: 30 }, 'fixture-key')).rejects.toThrow('under 30');
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test('VOX lookup returns a terminal clip ID with or without a media URL', () => {
  const completed = { id: 'vox-task', created_at: 1, finished_at: 2 };
  const envelope = { task_id: 'vox-task', success: true };
  expect(normalizeTask({ ...completed, response: { ...envelope, data: { id: 'vox-asset' } } }, { lookup: true }))
    .toMatchObject({ taskId: 'vox-task', status: 'succeeded', vocalClipId: 'vox-asset', mediaUrls: [] });
  expect(normalizeTask({
    ...completed, response: { ...envelope, data: {
      id: 'vox-asset', source_clip_id: 'source-song', status: 'complete', vocal_audio_url: 'https://cdn.example/vox.mp3',
    } },
  }, { lookup: true })).toMatchObject({
    taskId: 'vox-task', status: 'succeeded', vocalClipId: 'vox-asset', mediaUrls: ['https://cdn.example/vox.mp3'],
  });
});

test('unfinalized audio, clip and lyric previews do not count as results', () => {
  for (const data of [
    [{ audio_url: 'https://cdn.example/preview.mp3' }],
    { id: 'preview-clip', vocal_audio_url: 'https://cdn.example/preview-clip.mp3' },
    [{ text: 'preview text' }],
  ]) {
    const result = normalizeTask({ id: 'task', created_at: 1, response: { task_id: 'task', success: true, data } }, { lookup: true });
    expect(result).toMatchObject({ status: 'pending', success: false, mediaUrls: [] });
    expect(result.lyrics).toBeUndefined();
    expect(result.vocalClipId).toBeUndefined();
  }
});

test('completed song needs real deliverable audio or video instead of artwork', () => {
  const result = normalizeTask({
    id: 'music', finished_at: 2, response: {
      task_id: 'music', success: true,
      data: [{ image_url: 'https://cdn.example/art.png', url: 'https://cdn.example/cover.webp?x=1' }],
    },
  }, { lookup: true });
  expect(result).toMatchObject({ status: 'failed', success: false, mediaUrls: [], errorCode: 'missing_result' });
});

test('lookup rejects missing IDs, mismatched nested IDs and mismatched traces', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(Response.json({}))
    .mockResolvedValueOnce(Response.json({ id: 'wrong', finished_at: 2 }))
    .mockResolvedValueOnce(Response.json({ id: 'original', finished_at: 2, response: { task_id: 'wrong' } }))
    .mockResolvedValueOnce(Response.json({ id: 'original', trace_id: 'outer', finished_at: 2, response: { trace_id: 'inner' } }));
  vi.stubGlobal('fetch', fetchMock);
  await expect(retrieveTask('original', 'fixture-key')).rejects.toThrow('Task not found');
  await expect(retrieveTask('original', 'fixture-key')).rejects.toThrow('requested original task');
  await expect(retrieveTask('original', 'fixture-key')).rejects.toThrow('requested original task');
  await expect(retrieveTask('original', 'fixture-key')).rejects.toThrow('original task trace');
});
