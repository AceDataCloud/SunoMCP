# Suno for FastGPT

输入音乐提示词生成曲目，再用原任务 ID 取回音频。

[English](https://github.com/AceDataCloud/MCPs/blob/main/suno/fastgpt/README.md) · [服务与价格](https://platform.acedata.cloud/services/f2b646d8-3cfd-46ef-969a-1ea9eebde329?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen)

生成歌曲时可显式设置 `model` 为 `chirp-v6.1`，或选择 `chirp-v6.1-wild` 探索更多曲风与配器变化。

## 安装插件

1. 在 FastGPT 的 **工作台 → 系统工具 → + 安装工具 → 从插件市场安装** 中，搜索 **Suno 音乐 · Ace Data Cloud**（`acedataSuno`），核对作者为 **Ace Data Cloud** 后选择安装。[打开插件市场](https://cloud.fastgpt.io/config/tool/marketplace)
2. 团队安装需要商业版授权、系统管理员开启“允许团队上传插件”，并由团队管理员或所有者操作。也可请系统管理员统一安装。手动安装时，从[作者发行页](https://github.com/AceDataCloud/MCPs/releases/tag/fastgpt-suno-v0.2.10)下载 `.pkg` 和 `SHA256SUMS`，在安装菜单选择“从本地安装”，上传后确认导入。[FastGPT 安装说明](https://github.com/labring/FastGPT/blob/777de52c2c8d6cacf7373547ceeb65e599282172/document/content/plugin/team-installation.mdx)

## 获取密钥并连接

1. 登录 [Ace Data Cloud 应用管理](https://platform.acedata.cloud/console/applications?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen)，打开 **General Application（通用应用）**。确认已开通 [Suno 服务](https://platform.acedata.cloud/services/f2b646d8-3cfd-46ef-969a-1ea9eebde329?utm_source=fastgpt&utm_medium=referral&utm_campaign=evergreen)。
2. 点击图中 **①** 复制应用密钥，或在 **② Manage Keys → Create** 创建专用密钥。若启用 **Allowed APIs**，本例需要 `/suno/audios`, `/suno/tasks`。

![在 Ace 应用页复制已有密钥或打开密钥管理](assets/get-api-key-en.png)

3. 打开已安装的插件，在 **Ace Data Cloud API key** 中粘贴密钥原值并保存。无需 `Bearer` 前缀。团队安装和系统安装分别保存密钥。

## 运行第一个工作流

在 **Studio → Create Agent → Workflow** 新建工作流。从 **System Tools** 添加 **Suno by Ace Data Cloud / Generate Suno music** 和 **Retrieve Suno task**，激活两个工具并选择已配置的 **System secret**。连接 **Process starts → Generate Suno music → Retrieve Suno task → Basic / Assigned Reply**。生成工具按下表填写，其余留空：

| 字段 | 首次运行值 |
|---|---|
| Model | chirp-v6 |
| Instrumental | true |
| Duration | 10 |

**Prompt**：A short gentle instrumental piano melody for a sunrise, no vocals.

查询工具的 **Task ID** 选择 **Variable Reference → Generate Suno music → Task ID**。在 **Assigned Reply** 中用变量选择器插入查询工具的 status、success、taskId、mediaUrls 和 costCredits。选择 **Save Only**，再用 **Run Preview** 执行一次。若结果为 pending，保存 taskId；之后新建 **Process starts → Retrieve Suno task → Basic / Assigned Reply** 工作流，只填同一个 Task ID 查询。重跑生成工作流会再次提交并计费。
status=succeeded 且 success=true 后打开 mediaUrls。用 taskId 在 Ace Data Cloud 请求记录核对调用与 Credits；实际套餐换算与价格以当期为准。

以下 FastGPT 截图展示插件安装，以及**通过 FastGPT 只读查询此前已生成的任务**；并非新发起的 FastGPT 生成。

![FastGPT 插件状态 Normal，系统密钥已配置](assets/fastgpt-installed-configured.png)

![FastGPT 查询此前生成任务的工作流](assets/fastgpt-lookup-workflow.png)

![FastGPT Run Preview 返回此前生成的媒体](assets/fastgpt-lookup-result.png)

多个已有任务可用 **Retrieve Suno tasks** 输入 1–20 个 Task ID，一次只读查询。逐项检查状态；只有全部成功时批次才算成功。此工具不会提交新生成。

如果有请求的任务未返回，或返回的任务 ID 无法对应，批量结果会保持待完成。请核对已有任务 ID，不要重新提交生成。

### 其他 Suno 工具

- **优化 Suno 音乐风格**使用 `/suno/style`，直接返回优化后的 `upsampledTags` 文本。
- **生成 Suno 歌词**使用 `/suno/lyrics`，可选 `default` 或 `remi-v1`，返回带标题、正文和风格标签的 `lyrics`。
- **提取 Suno 短人声片段（VOX）**使用 `/suno/vox`，提交已有音频 ID、开始和结束秒数，片段须短于 30 秒。使用同一任务 ID 查询，终态的 `vocalClipId` 可直接用于后续步骤。API 提供播放链接时，链接出现在 `mediaUrls`。

对启用 **Allowed APIs** 的密钥，请加入要使用的接口。批量查询的每一项保留上述终态结果。漏回的原任务保持批次 pending，返回任务身份不一致或重复时报告错误。

## 本地调试

[examples/generate.json](https://github.com/AceDataCloud/MCPs/blob/main/suno/fastgpt/examples/generate.json) 不含密钥。把真实密钥写入本地 .secrets.local.json，内容为 {"apiKey":"YOUR_OWN_KEY"}，然后运行：

~~~sh
pnpm install --frozen-lockfile
pnpm exec fastgpt-plugin debug . --run --tool generate --input-file examples/generate.json --secrets-file .secrets.local.json
pnpm exec fastgpt-plugin build --entry . --output ./dist
pnpm exec fastgpt-plugin check --entry . --output ./dist
pnpm exec fastgpt-plugin pack --entry . --dist ./dist --output ./out
~~~

若 pending，另建本地 examples/retrieve.local.json，内容为 {"taskId":"返回的任务 ID"}；只运行：

~~~sh
pnpm exec fastgpt-plugin debug . --run --tool retrieveTask --input-file examples/retrieve.local.json --secrets-file .secrets.local.json
~~~

本地密钥文件已由 Git 忽略。

## 常见问题

401/403 检查密钥、权限与余额；400 核对参数；429 降低并发；超时、5xx 或任务失败先查原任务和请求记录，不要自动重试付费生成。客服只需 taskId 或 traceId，不需要密钥。

插件只向 api.acedata.cloud 发送所选输入和令牌。[隐私说明](https://github.com/AceDataCloud/MCPs/blob/main/suno/fastgpt/PRIVACY.md) · [源码与问题反馈](https://github.com/AceDataCloud/MCPs/issues)。

## 截图范围

FastGPT 截图为 2026-10-09 的自建 4.15.8 实例，显示旧名称和0.1.0插件。当前可安装版本和动作名称以市场为准。
