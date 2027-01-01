import {
  createToolHandler,
  defineToolSet,
  type InputSchemaMetaType,
  type OutputSchemaMetaType,
  type SecretSchemaMetaType
} from '@fastgpt-plugin/sdk-factory';
import z from 'zod';

import {
  submitGeneration, optimizeStyle, generateLyrics, extractVocalClip, retrieveTask, retrieveTasks
} from './src/client.ts';

const secretSchema = z.object({
  apiKey: z.string().min(1).meta({
    title: 'Ace Data Cloud API key',
    description: 'Create an application API key at platform.acedata.cloud. Do not include Bearer.',
    isSecret: true
  } satisfies SecretSchemaMetaType)
});

const outputSchema = z.object({
  taskId: z.string().meta({ title: 'Task ID' } satisfies OutputSchemaMetaType),
  traceId: z.string().meta({ title: 'Trace ID' } satisfies OutputSchemaMetaType),
  status: z.enum(['pending', 'succeeded', 'failed']).meta({ title: 'Task status' } satisfies OutputSchemaMetaType),
  success: z.boolean().meta({ title: 'Succeeded' } satisfies OutputSchemaMetaType),
  mediaUrls: z.array(z.string()).meta({ title: 'Media URLs' } satisfies OutputSchemaMetaType),
  costCredits: z.number().nullable().meta({ title: 'Reported Credits' } satisfies OutputSchemaMetaType),
  upsampledTags: z.string().optional().meta({ title: 'Optimized style' } satisfies OutputSchemaMetaType),
  lyrics: z.array(z.object({
    title: z.string(),
    text: z.string(),
    tags: z.array(z.string()),
  })).optional().meta({ title: 'Lyric variants' } satisfies OutputSchemaMetaType),
  vocalClipId: z.string().optional().meta({ title: 'Vocal clip ID' } satisfies OutputSchemaMetaType),
  errorCode: z.literal('missing_result').optional().meta({ title: 'Result error' } satisfies OutputSchemaMetaType)
});

const generateInput = z.object({
  prompt: z.string().trim().min(1).max(10000).meta({ title: 'Prompt', isToolParam: true } satisfies InputSchemaMetaType),
  model: z.string().trim().min(1).max(256).default('chirp-v6').describe('Use chirp-v6.1 or chirp-v6.1-wild for Suno V6.1.').meta({ title: 'Model' } satisfies InputSchemaMetaType),
  instrumental: z.boolean().default(true).meta({ title: 'Instrumental' } satisfies InputSchemaMetaType),
  duration: z.number().int().min(10).max(360).default(10).meta({ title: 'Duration' } satisfies InputSchemaMetaType),
});

const generateHandler = createToolHandler({
  inputSchema: generateInput,
  outputSchema,
  secretSchema,
  handler: async (input, ctx) => submitGeneration(generateInput.parse(input), ctx.secrets?.apiKey ?? '')
});

const textPrompt = z.string().trim().min(1).meta({
  title: 'Prompt', isToolParam: true
} satisfies InputSchemaMetaType);

const styleInput = z.object({ prompt: textPrompt });
const styleHandler = createToolHandler({
  inputSchema: styleInput,
  outputSchema,
  secretSchema,
  handler: async (input, ctx) => optimizeStyle(styleInput.parse(input).prompt, ctx.secrets?.apiKey ?? '')
});

const lyricsInput = z.object({
  prompt: textPrompt,
  model: z.enum(['default', 'remi-v1']).default('default').meta({ title: 'Lyrics model' } satisfies InputSchemaMetaType),
});
const lyricsHandler = createToolHandler({
  inputSchema: lyricsInput,
  outputSchema,
  secretSchema,
  handler: async (input, ctx) => {
    const { prompt, model } = lyricsInput.parse(input);
    return generateLyrics(prompt, model, ctx.secrets?.apiKey ?? '');
  }
});

const voxInput = z.object({
  audioId: z.string().trim().min(1).meta({ title: 'Existing Suno audio ID', isToolParam: true } satisfies InputSchemaMetaType),
  start: z.number().nonnegative().meta({ title: 'Start (seconds)', isToolParam: true } satisfies InputSchemaMetaType),
  end: z.number().positive().meta({
    title: 'End (seconds)', description: 'The interval must be shorter than 30 seconds.', isToolParam: true
  } satisfies InputSchemaMetaType),
});
const voxHandler = createToolHandler({
  inputSchema: voxInput,
  outputSchema,
  secretSchema,
  handler: async (input, ctx) => extractVocalClip(voxInput.parse(input), ctx.secrets?.apiKey ?? '')
});

const retrieveHandler = createToolHandler({
  inputSchema: z.object({
    taskId: z.string().trim().min(1).meta({
      title: 'Task ID',
      description: 'Bind to Generate → Task ID. Querying this ID does not generate again.',
      isToolParam: true
    } satisfies InputSchemaMetaType)
  }),
  outputSchema,
  secretSchema,
  handler: async (input, ctx) => retrieveTask(input.taskId, ctx.secrets?.apiKey ?? '')
});

const batchOutputSchema = z.object({
  status: z.enum(['pending', 'succeeded', 'failed']).meta({ title: 'Batch status' } satisfies OutputSchemaMetaType),
  success: z.boolean().meta({ title: 'All succeeded' } satisfies OutputSchemaMetaType),
  taskIds: z.array(z.string()).meta({ title: 'Requested task IDs' } satisfies OutputSchemaMetaType),
  mediaUrls: z.array(z.string()).meta({ title: 'Completed media URLs' } satisfies OutputSchemaMetaType),
  items: z.array(outputSchema).meta({ title: 'Tasks' } satisfies OutputSchemaMetaType)
});

const batchHandler = createToolHandler({
  inputSchema: z.object({
    taskIds: z.array(z.string().trim().min(1)).min(1).max(20).meta({
      title: 'Task IDs',
      description: 'Existing task IDs only. Batch retrieval never submits a new generation.'
    } satisfies InputSchemaMetaType)
  }),
  outputSchema: batchOutputSchema,
  secretSchema,
  handler: async (input, ctx) => retrieveTasks(input.taskIds, ctx.secrets?.apiKey ?? '')
});

export default defineToolSet({
  manifest: {
    pluginId: 'acedataSuno',
    version: '0.2.10',
    name: { en: 'Suno by Ace Data Cloud', 'zh-CN': 'Suno 音乐 · Ace Data Cloud' },
    description: {
      en: 'Generate Suno music and lyrics, refine style, extract a short vocal clip, and retrieve the original task.',
      'zh-CN': '生成 Suno 音乐和歌词、优化风格、提取短人声片段，并查询原任务。'
    },
    versionDescription: { en: 'Illustrated installation, API key setup and first workflow in English and Chinese', 'zh-CN': '中英文图文指南：安装、配置应用密钥及运行第一个工作流' },
    author: 'Ace Data Cloud',
    repoUrl: 'https://github.com/AceDataCloud/MCPs/tree/main/suno/fastgpt',
    tutorialUrl: 'https://github.com/AceDataCloud/MCPs/tree/main/suno/fastgpt#quick-start',
    tags: ['multimodal'],
    permission: []
  },
  secretSchema,
  children: [
    {
      id: 'generate',
      name: { en: 'Generate Suno music', 'zh-CN': '生成Suno 音乐' },
      description: { en: 'Submit one Suno generation and return its task ID.', 'zh-CN': '提交一次Suno 音乐生成并返回任务 ID。' },
      toolDescription: 'Submit once. Do not call again to check a pending task.',
      handler: generateHandler
    },
    {
      id: 'optimizeStyle',
      name: { en: 'Optimize Suno style', 'zh-CN': '优化 Suno 音乐风格' },
      description: { en: 'Refine a style prompt and return optimized text.', 'zh-CN': '优化音乐风格提示词并返回文本。' },
      toolDescription: 'Use the optimized style text for a later creation.',
      handler: styleHandler
    },
    {
      id: 'generateLyrics',
      name: { en: 'Generate Suno lyrics', 'zh-CN': '生成 Suno 歌词' },
      description: { en: 'Create lyric variants with titles and genre tags.', 'zh-CN': '根据提示词生成带标题和风格标签的歌词。' },
      toolDescription: 'Return finished lyric variants directly.',
      handler: lyricsHandler
    },
    {
      id: 'extractVocalClip',
      name: { en: 'Extract Suno vocal clip (VOX)', 'zh-CN': '提取 Suno 短人声片段（VOX）' },
      description: {
        en: 'Submit a vocal clip from an existing Suno audio ID and time range under 30 seconds.',
        'zh-CN': '用已有 Suno 音频 ID 提取不足 30 秒的人声片段。'
      },
      toolDescription: 'Submit once, then retrieve the same task ID. The completed clip may return an ID with no download URL.',
      handler: voxHandler
    },
    {
      id: 'retrieveTasks',
      name: { en: 'Retrieve Suno tasks', 'zh-CN': '批量查询任务' },
      description: { en: 'Read existing task IDs without submitting a generation.', 'zh-CN': '只读查询已有任务 ID，不重新生成。' },
      toolDescription: 'Use only existing task IDs. Each item retains its own pending, failed, or succeeded state.',
      handler: batchHandler
    },
    {
      id: 'retrieveTask',
      name: { en: 'Retrieve Suno task', 'zh-CN': '查询任务' },
      description: { en: 'Read the status and result of an existing Suno task.', 'zh-CN': '读取已有Suno 音乐任务的状态和结果。' },
      toolDescription: 'Read an existing task by ID without submitting a new generation.',
      handler: retrieveHandler
    }
  ]
});
