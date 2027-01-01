export type Lyric = { title: string; text: string; tags: string[] };

export type TaskResult = {
  taskId: string;
  traceId: string;
  status: 'pending' | 'succeeded' | 'failed';
  success: boolean;
  mediaUrls: string[];
  costCredits: number | null;
  upsampledTags?: string;
  lyrics?: Lyric[];
  vocalClipId?: string;
  errorCode?: 'missing_result';
};

export type GenerateInput = {
  prompt: string;
  model: string;
  instrumental: boolean;
  duration: number;
};

const GENERATE_PATH = '/suno/audios';
const TASK_PATH = '/suno/tasks';
const successful = new Set(['succeeded', 'success', 'complete', 'completed', 'finished']);
const failed = new Set(['failed', 'failure', 'error', 'cancelled', 'canceled', 'rejected']);
const pending = new Set(['pending', 'queued', 'processing', 'running', 'in_progress', 'accepted', 'submitted', 'waiting']);
const mediaKeys = new Set(['url', 'audio_url', 'raw_audio_url', 'vocal_audio_url', 'video_url', 'file_url', 'media_url']);
const coverFile = /\.(?:png|jpe?g|webp|gif|svg|avif)(?:[?#]|$)/i;

type TaskOptions = { lookup?: boolean; taskId?: string; textResult?: 'style' | 'lyrics' };

function obj(value: unknown): Record<string, unknown> | null {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown> : null;
}

function str(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function id(value: unknown): string {
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function taskKey(value: string): string {
  return /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(value) ? value.toLowerCase() : value;
}

function states(data: Record<string, unknown> | null): string[] {
  return [str(data?.status).toLowerCase(), str(data?.state).toLowerCase()].filter(Boolean);
}

function unavailable(data: Record<string, unknown>): boolean {
  return data.success === false || Boolean(data.error) ||
    states(data).some((state) => pending.has(state) || failed.has(state));
}

function mediaUrls(value: unknown): string[] {
  const urls = new Set<string>();
  function add(value: unknown): void {
    if (typeof value === 'string' && /^https:\/\//.test(value) && !coverFile.test(value)) urls.add(value);
  }
  function visit(node: unknown): void {
    if (Array.isArray(node)) { node.forEach(visit); return; }
    const data = obj(node);
    if (!data || unavailable(data)) return;
    for (const [key, child] of Object.entries(data)) {
      if (mediaKeys.has(key)) add(child);
      else if (key === 'media_urls' && Array.isArray(child)) child.forEach(add);
      else if (['data', 'content', 'result', 'output', 'audios', 'videos', 'items', 'task', 'stem_sets'].includes(key)) visit(child);
    }
  }
  visit(value);
  return [...urls];
}

function lyricsFrom(value: unknown): Lyric[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((value) => {
    const lyric = obj(value);
    const text = str(lyric?.text);
    if (!lyric || !text.trim() || unavailable(lyric)) return [];
    return [{
      title: str(lyric.title),
      text,
      tags: Array.isArray(lyric.tags) ? lyric.tags.filter((tag): tag is string => typeof tag === 'string') : [],
    }];
  });
}

function vocalClipIdFrom(data: Record<string, unknown> | null): string {
  if (!data || unavailable(data)) return '';
  // The VOX endpoint can return just the clip ID, or a full object with clip metadata.
  const voxFields = ['vocal_audio_url', 'source_clip_id', 'vocal_start_s', 'vocal_end_s', 'wave_response'];
  const isVox = voxFields.some((key) => key in data) ||
    Object.keys(data).every((key) => ['id', 'status', 'state'].includes(key));
  return isVox ? str(data.id).trim() : '';
}

export function normalizeTask(body: unknown, options: TaskOptions = {}): TaskResult {
  const data = obj(body);
  if (!data) throw new Error('Ace Data Cloud returned an invalid task response.');
  if (options.lookup && Object.keys(data).length === 0) {
    throw new Error('Task not found. Check the original task ID and its retention window.');
  }

  let responseValue: unknown = data.response;
  if (typeof responseValue === 'string') {
    try { responseValue = JSON.parse(responseValue); } catch { responseValue = null; }
  }
  const response = obj(responseValue);
  const task = obj(data.task);
  const ids = [data.task_id, data.id, task?.id, response?.task_id].map(id).filter(Boolean);
  const taskId = options.taskId || ids[0] || '';
  if ((options.lookup && !ids.length) || ids.some((value) => taskKey(value) !== taskKey(taskId))) {
    throw new Error('The response did not match the requested original task.');
  }
  const traces = [data.trace_id, response?.trace_id, task?.trace_id].map(str).filter(Boolean);
  const traceId = traces[0] || '';
  if (traces.some((trace) => trace !== traceId)) {
    throw new Error('The response did not match the original task trace.');
  }

  const payload = response ?? ('response' in data ? null : data);
  const content = obj(payload?.data);
  const upsampledTags = str(content?.upsampled_tags).trim();
  const lyrics = lyricsFrom(payload?.data);
  const vocalClipId = vocalClipIdFrom(content);
  const urls = mediaUrls(payload);
  const hasResult = options.textResult === 'style' ? Boolean(upsampledTags) :
    options.textResult === 'lyrics' ? lyrics.length > 0 :
      urls.length > 0 || Boolean(upsampledTags || vocalClipId) || lyrics.length > 0;
  const outerStates = [...states(data), ...states(task)];
  const allStates = [...outerStates, ...states(response), ...states(content)];
  const outerPending = outerStates.some((state) => pending.has(state));
  const hasFailure = allStates.some((state) => failed.has(state)) ||
    data.success === false || response?.success === false || Boolean(data.error) || Boolean(response?.error);
  const hasFinish = data.finished_at != null && data.finished_at !== '';
  const lookup = options.lookup || 'created_at' in data || 'response' in data;
  const terminal = hasFinish || outerStates.some((state) => successful.has(state)) ||
    (!lookup && (Boolean(options.textResult) || (data.success === true && hasResult)));
  const waiting = ('finished_at' in data && !hasFinish) || allStates.some((state) => pending.has(state)) || !terminal;
  const status: TaskResult['status'] = outerPending ? 'pending' : hasFailure ? 'failed' :
    waiting ? 'pending' : hasResult ? 'succeeded' : 'failed';
  const cost = obj(response?.cost) ?? obj(data.cost);
  const amount = cost?.amount;

  return {
    taskId, traceId, status, success: status === 'succeeded',
    mediaUrls: status === 'succeeded' && !options.textResult ? urls : [],
    costCredits: typeof amount === 'number' && Number.isFinite(amount) ? amount : null,
    ...(status === 'succeeded' && upsampledTags ? { upsampledTags } : {}),
    ...(status === 'succeeded' && lyrics.length ? { lyrics } : {}),
    ...(status === 'succeeded' && vocalClipId ? { vocalClipId } : {}),
    ...(status === 'failed' && !hasFailure ? { errorCode: 'missing_result' as const } : {}),
  };
}

async function post(path: string, apiKey: string, payload: Record<string, unknown>, extraHeaders: Record<string, string> = {}): Promise<unknown> {
  const key = apiKey.trim();
  if (!key || /^Bearer\s/i.test(key)) throw new Error('Enter the Ace Data Cloud API key without the Bearer prefix.');
  let response: Response;
  try {
    response = await fetch('https://api.acedata.cloud' + path, {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json', ...extraHeaders },
      body: JSON.stringify(payload),
      redirect: 'error',
      signal: AbortSignal.timeout(60000)
    });
  } catch {
    throw new Error('Connection failed. Check the original request history before submitting again.');
  }
  if (!response.ok) throw new Error('Ace Data Cloud HTTP ' + response.status + '. Check key, service access, balance, and request history.');
  try { return await response.json(); }
  catch { throw new Error('Ace Data Cloud returned invalid JSON. Check request history.'); }
}

export async function submitGeneration(input: GenerateInput, apiKey: string): Promise<TaskResult> {
  const payload: Record<string, unknown> = {
    prompt: input.prompt,
    model: input.model,
    instrumental: input.instrumental,
    duration: input.duration,
    action: 'generate',
    custom: false,
    async: true,
  };
  const body = await post(GENERATE_PATH, apiKey, payload);
  const result = normalizeTask(body);
  if (result.status === 'pending' && !result.taskId) throw new Error('Generation was accepted without a task ID. Check request history before retrying.');
  return result;
}

export async function optimizeStyle(prompt: string, apiKey: string): Promise<TaskResult> {
  return normalizeTask(await post('/suno/style', apiKey, { prompt }), { textResult: 'style' });
}

export async function generateLyrics(prompt: string, model: 'default' | 'remi-v1', apiKey: string): Promise<TaskResult> {
  return normalizeTask(await post('/suno/lyrics', apiKey, { prompt, model }), { textResult: 'lyrics' });
}

export async function extractVocalClip(input: { audioId: string; start: number; end: number }, apiKey: string): Promise<TaskResult> {
  if (input.start < 0 || input.end <= input.start || input.end - input.start >= 30) {
    throw new Error('Use a vocal interval with 0 ≤ start < end and a duration under 30 seconds.');
  }
  const result = normalizeTask(await post('/suno/vox', apiKey, {
    audio_id: input.audioId, vocal_start: input.start, vocal_end: input.end, async: true
  }));
  if (result.status === 'pending' && !result.taskId) {
    throw new Error('VOX returned no task ID. Check request history before submitting again.');
  }
  return result;
}

export async function retrieveTask(taskId: string, apiKey: string): Promise<TaskResult> {
  const body = await post(TASK_PATH, apiKey, { action: 'retrieve', id: taskId });
  return normalizeTask(body, { lookup: true, taskId });
}

export async function retrieveTasks(taskIds: string[], apiKey: string): Promise<{ status: 'pending' | 'succeeded' | 'failed'; success: boolean; taskIds: string[]; mediaUrls: string[]; items: TaskResult[] }> {
  if (taskIds.length === 0 || taskIds.length > 20 || taskIds.some((taskId) => !taskId.trim())) {
    throw new Error('Provide 1 to 20 existing task IDs.');
  }
  const requested = new Set(taskIds.map(taskKey));
  if (requested.size !== taskIds.length) throw new Error('Task IDs must be unique.');
  const body = await post(TASK_PATH, apiKey, { action: 'retrieve_batch', ids: taskIds });
  const envelope = obj(body);
  const rawItems = Array.isArray(body)
    ? body
    : Array.isArray(envelope?.items) ? envelope.items
    : Array.isArray(envelope?.tasks) ? envelope.tasks
    : Array.isArray(envelope?.data) ? envelope.data
    : null;
  if (!rawItems) throw new Error('The response did not contain a task list.');
  const ids = new Set<string>();
  const items = rawItems.filter((item) => item !== null).map((item) => {
    const task = normalizeTask(item, { lookup: true });
    const key = taskKey(task.taskId);
    if (!requested.has(key) || ids.has(key)) {
      throw new Error('The response did not match the requested original tasks.');
    }
    ids.add(key);
    return task;
  });
  const status = items.length !== taskIds.length || items.some((item) => item.status === 'pending')
    ? 'pending'
    : items.some((item) => item.status === 'failed') ? 'failed' : 'succeeded';
  return {
    status,
    success: status === 'succeeded',
    taskIds,
    mediaUrls: status === 'succeeded' ? [...new Set(items.flatMap((item) => item.mediaUrls))] : [],
    items
  };
}
