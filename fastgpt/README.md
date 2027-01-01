# Suno for FastGPT

Write a music prompt, generate a track and retrieve the audio using the original task ID.

[简体中文](https://github.com/AceDataCloud/MCPs/blob/main/suno/fastgpt/README_zh_CN.md) · [Service and pricing](https://platform.acedata.cloud/services/f2b646d8-3cfd-46ef-969a-1ea9eebde329?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen)

To generate a song with V6.1, set `model` to `chirp-v6.1`. Choose `chirp-v6.1-wild` for more variation in style and instrumentation.

## Install the plugin

1. In FastGPT, open **Workspace → System Tools → Install tools → Install from Marketplace**. Search for **Suno by Ace Data Cloud** (`acedataSuno`), check that the author is **Ace Data Cloud**, and select **Install**. [Open Marketplace](https://cloud.fastgpt.io/config/tool/marketplace)
2. Team installation requires a commercial license, the **Allow team plugin uploads** setting, and a team admin or owner. A system admin can also install the plugin centrally. For local installation, download the `.pkg` and `SHA256SUMS` from the [author release](https://github.com/AceDataCloud/MCPs/releases/tag/fastgpt-suno-v0.2.10), choose **Install from local**, upload the package and confirm the import. [FastGPT installation guide](https://github.com/labring/FastGPT/blob/777de52c2c8d6cacf7373547ceeb65e599282172/document/content/plugin/team-installation.mdx)

## Get an API key and connect

1. Sign in to [Ace Data Cloud Applications](https://platform.acedata.cloud/console/applications?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen), open **General Application**, and check access to the [Suno service](https://platform.acedata.cloud/services/f2b646d8-3cfd-46ef-969a-1ea9eebde329?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen).
2. Use **①** in the screenshot to copy an application key, or open **② Manage Keys → Create** for a dedicated key. If you restrict **Allowed APIs**, enable `/suno/audios`, `/suno/tasks` for this example.

![Copy an application key or open Manage Keys in the Ace console](assets/get-api-key-en.png)

3. Open the installed plugin’s settings. Paste the raw key into **Ace Data Cloud API key** and save. Omit the `Bearer` prefix. Team and system installations store their credentials separately.

## Run your first workflow

In **Studio → Create Agent → Workflow**, start with **Process starts**. From **System Tools**, add **Suno by Ace Data Cloud / Generate Suno music** and **Retrieve Suno task**. Activate both tools with the configured **System secret**. Connect **Process starts → Generate Suno music → Retrieve Suno task → Basic / Assigned Reply**. Enter:

| Generate field | First-run value |
|---|---|
| Model | chirp-v6 |
| Instrumental | true |
| Duration | 10 |

**Prompt**: A short gentle instrumental piano melody for a sunrise, no vocals.

For **Retrieve Suno task → Task ID**, choose **Variable Reference → Generate Suno music → Task ID**. In **Assigned Reply**, insert the Retrieve Suno task outputs (status, success, taskId, mediaUrls, and costCredits) with the variable picker. Choose **Save Only**, then **Run Preview** once. If status is pending, save taskId. To check later, create a separate **Process starts → Retrieve Suno task → Basic / Assigned Reply** workflow and enter that same ID. Running the generation workflow again submits and bills another generation.

When status is succeeded and success is true, open a link from mediaUrls. Match the task ID and reported Credits with Ace Data Cloud request history; pricing and your package exchange rate may change.

The FastGPT screenshots below show installation and a **read-only query of a previously generated task**. They do not show a new FastGPT generation.

![Installed plugin with Normal status and Configured system key](assets/fastgpt-installed-configured.png)

![FastGPT workflow querying a previously generated task](assets/fastgpt-lookup-workflow.png)

![Previously generated media returned in FastGPT Run Preview](assets/fastgpt-lookup-result.png)

For several existing tasks, **Retrieve Suno tasks** accepts 1–20 Task IDs and queries them in one read-only call. Check each item’s status; a batch is complete only when all items succeed. This does not submit new generation.

A batch stays pending if the API omits a requested task. It rejects mismatched or duplicate returned IDs. Recheck the original IDs before running the lookup again.

### Additional Suno tools

| Tool | Input | Result |
| --- | --- | --- |
| **Optimize Suno style** | A style prompt | `upsampledTags`, ready to use as style text |
| **Generate Suno lyrics** | A prompt and the optional `default` or `remi-v1` model | `lyrics` variants with `title`, `text`, and `tags` |
| **Extract Suno vocal clip (VOX)** | An existing Suno audio ID and a range with `0 ≤ start < end` and a duration below 30 seconds | An original task ID to query in **Retrieve Suno task** |

Style and lyric results arrive directly. For VOX, query the same ID until it succeeds. Use `vocalClipId` for the extracted clip and `mediaUrls` when the API provides a playback link. A complete clip can carry only its ID. These result fields are also available in each batch item.

## Test from the command line

[examples/generate.json](https://github.com/AceDataCloud/MCPs/blob/main/suno/fastgpt/examples/generate.json) contains no credentials. Create a local .secrets.local.json containing {"apiKey":"YOUR_OWN_KEY"}, then:

~~~sh
pnpm install --frozen-lockfile
pnpm exec fastgpt-plugin debug . --run --tool generate --input-file examples/generate.json --secrets-file .secrets.local.json
pnpm exec fastgpt-plugin build --entry . --output ./dist
pnpm exec fastgpt-plugin check --entry . --output ./dist
pnpm exec fastgpt-plugin pack --entry . --dist ./dist --output ./out
~~~

For a pending result, create a local examples/retrieve.local.json with {"taskId":"THE_RETURNED_TASK_ID"}. Use the same secret file and run only:

~~~sh
pnpm exec fastgpt-plugin debug . --run --tool retrieveTask --input-file examples/retrieve.local.json --secrets-file .secrets.local.json
~~~

Local secret files are ignored by Git. Do not publish them.

## Troubleshooting

| What you see | What to do |
|---|---|
| 401 / 403 | Check key, expiration, Suno access, Allowed APIs, and balance. |
| 400 | Start with the exact first-run fields and inspect the rejected parameter. |
| pending / no media | Query only the same task ID later. |
| 429 | Wait and lower concurrency; never enable automatic paid generation retries. |
| timeout / 5xx / failed | Inspect the original task and request history before resubmitting. Give support the task or trace ID, never your key. |

The plugin sends the selected inputs and token to api.acedata.cloud. Calls follow [current pricing](https://platform.acedata.cloud/services/f2b646d8-3cfd-46ef-969a-1ea9eebde329?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen). [Privacy](https://github.com/AceDataCloud/MCPs/blob/main/suno/fastgpt/PRIVACY.md) · [Source and support](https://github.com/AceDataCloud/MCPs/issues).

## Screenshot scope

FastGPT screenshots below/above are real self-hosted FastGPT 4.15.8 test captures from 2026-10-09. They show the earlier display names and plugin 0.1.0. Use the Marketplace to check the installable version and current tool names.
