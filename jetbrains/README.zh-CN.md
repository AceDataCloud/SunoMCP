# Suno

[English](README.md)

在 JetBrains IDE 中用 Suno 生成音乐并查询最终结果。 插件由 Ace Data Cloud 独立提供。

## 安装

在 **Settings → Plugins → Marketplace** 搜索 **Suno**，核对发布者 Ace Data Cloud。[市场查询](https://plugins.jetbrains.com/plugin/30782-suno-mcp)。若未显示当前兼容版本，可在齿轮菜单用 **Install Plugin from Disk** 安装从可信来源取得的该插件 ZIP。

## 用原生面板完成第一次请求

下面的操作使用服务页签。较旧的版本若只显示 MCP 配置，请使用下方 AI Assistant 步骤。

1. 打开 **Settings → Tools → Suno MCP → Suno**。点 **Get API key**，将有本服务权限的应用 Key 粘到 **Application API Key**。这个页签关闭时会清除内存中的 Key。
2. 点 **List models** 查看支持的型号，点 **Current pricing** 核价，把所选型号填入 **Model (choose explicitly)**。
3. 在 **Prompt** 输入 `A gentle acoustic melody with fingerpicked guitar.`，点 **Generate music**。确认接受一次请求的费用后点 **Submit once**。
4. 成功后打开返回的音乐。如果返回任务 ID，保留该值，在 **Existing task ID** 输入或确认原值，再点 **Check existing task**。若仍在处理，继续查原 ID。

`suno_generate_music` · `suno_get_task(task_id="TASK_ID")`

## 连接 AI Assistant（HTTP）

1. 打开 **Settings → Tools → Suno MCP**，选择 **AI Assistant MCP (optional)** 页签。登录 [Applications](https://platform.acedata.cloud/console/applications?utm_source=jetbrains_marketplace&utm_medium=referral&utm_campaign=evergreen)，在 **General application** 复制有本服务权限的应用 Key。若尚无 Key，先创建。
2. 把原始值粘到 **API Token**，点 **Apply** 保存，再点 **Copy HTTP Config**。复制的配置包含凭据，请仅在自己的 IDE 中使用。
3. 打开 **Settings → Tools → AI Assistant → Model Context Protocol (MCP)**，点 **Add**，选 **HTTP**，粘贴配置并保存。确认服务器已连接，在 AI Assistant 聊天中调用下面的工具。

调用 `suno_list_models`，查看支持的型号。

### 本地 STDIO 连接

若需要本地运行，先安装 [uv](https://docs.astral.sh/uv/)，确认 IDE 能找到 `uvx`。在配置页保存凭据后，点 **Copy STDIO Config**。在 AI Assistant 的 **Add** 对话框选 **STDIO** 并粘贴。该配置启动 `mcp-suno`。两种连接方式选一种即可。

## 凭据和排错

登录 [Applications](https://platform.acedata.cloud/console/applications?utm_source=jetbrains_marketplace&utm_medium=referral&utm_campaign=evergreen)，复制 **General application** 的应用 Key。如果还没有 Key，请先创建。通过 **Manage Keys → Create** 可以另建专用 Key，检查有效期、用量上限和 **Allowed APIs**，以及[当前价格](https://platform.acedata.cloud/models?utm_source=jetbrains_marketplace&utm_medium=referral&utm_campaign=evergreen)。

![在应用卡片复制 Key 或管理凭据](https://raw.githubusercontent.com/AceDataCloud/NanoBananaDify/2522b2f57210597af2db866445319334a1677a23/_assets/tutorial/get-api-key-en.png)

工具列表为空时，检查 AI Assistant 中服务器状态并刷新工具。401 时检查凭据和过期时间。403 时检查该凭据的服务权限。连接配置含凭据，请勿提交到项目或分享。

JetBrains 官方参考图（示例界面）

![Marketplace](_assets/marketplace-official.png) · [JetBrains Plugins](https://www.jetbrains.com/help/idea/managing-plugins.html)

![MCP](_assets/mcp-http-official.png) · [JetBrains MCP](https://www.jetbrains.com/help/ai-assistant/mcp.html#connect-to-an-mcp-server)

[插件源码](https://github.com/AceDataCloud/SunoMCP) · [PyPI](https://pypi.org/project/mcp-suno/)

[服务说明](https://platform.acedata.cloud/documents/suno-mcp?utm_source=jetbrains_marketplace&utm_medium=referral&utm_campaign=evergreen) · [服务工具与配置](../README.md) · [JetBrains MCP](https://www.jetbrains.com/help/ai-assistant/mcp.html#connect-to-an-mcp-server)

MIT
