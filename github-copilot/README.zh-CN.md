# Suno

![Suno](assets/icon.png)

排查播放器或 CLI 提前交付 Suno 预览的问题，跟踪已有任务的轮询、最终音轨和错误处理。也可校验本地音频素材，或按需生成新歌。[English](README.md)

```sh
copilot plugin marketplace add AceDataCloud/MCPs
copilot plugin install suno@acedatacloud
```

## 在自己的项目里复现提前下载

在使用 Suno 的仓库打开 Copilot CLI，直接输入：

```text
/suno:suno-music 我们的等待命令偶尔把预览当成品。请复现，修好等待命令和用户看到的状态，再跑一遍验收。
```

也可以在项目环境里手动执行。先把 `SUNO_SKILL` 设成插件安装后存放 SKILL.md 的目录，确认当前环境可以运行 Suno CLI。

```sh
python3 "$SUNO_SKILL/scripts/replay_wait.py" \
  --status-command 'suno task {task_id}' \
  -- suno wait '{task_id}' --json --interval 0 --timeout 5
```

前两项检查预览之后成功或失败时，等待命令交付什么；后两项单独检查用户看到的状态。提前交付、丢失错误或错误显示“已完成”都会以 1 退出，并列出失败项。四项都通过才以 0 退出。全程无须账号。[从源码或自有 CLI 运行](skills/suno-music/SKILL.md#reproduce-early-completion)

## 找回已有歌曲

手上已有查询结果时，在技能目录运行 `python3 scripts/resolve_audio.py --task-id 原任务ID task.json`。任务还在进行时，它返回退出码 3，输出中没有音频地址；任务已完成且有两首歌时，它列出候选 ID。加上 `--track-id 音轨ID` 再运行，即可得到选中音轨的最终音频地址。全程只读本地文件。[音轨解析工具](skills/suno-music/scripts/resolve_audio.py)

给出原始任务 ID 和想要的音轨 ID，Copilot 可以判断任务是否完成、该音轨是否已有最终音频，或者说明失败及查不到记录的原因。对于已保存的 PCM WAV，还可以按播放器的采样率、声道和时长要求校验。[原任务恢复与 WAV 校验](skills/suno-music/SKILL.md)

使用 Suno 工具时，安装 [uv](https://docs.astral.sh/uv/)，在启动 Copilot 的私有环境设置应用密钥 `ACEDATACLOUD_SUNO_API_TOKEN`。用 `suno_list_models` 查看选项，用原任务 ID 查回已有结果。用户要求生成新曲时才调用生成工具并按账号计费。[应用密钥](https://platform.acedata.cloud/console/applications)

本插件由 Ace Data Cloud 维护。[隐私政策](https://platform.acedata.cloud/privacy) · [支持](mailto:support@acedata.cloud)

运行 `copilot plugin list` 查看已安装的旧 ID。若为 `suno-by-ace-data-cloud@acedatacloud-suno-copilot` 或 `suno-by-ace-data-cloud@ace-data-cloud`，使用 `copilot plugin uninstall` 加该 ID 卸载。保留原环境密钥，再按上面的命令安装 `suno@acedatacloud`。运行 `copilot mcp list` 核对只有一个 `ace-suno` 连接。

也可单独添加 `AceDataCloud/SunoMCP` 市场，再安装 `suno@acedatacloud-suno-copilot`。同一配置选一个来源即可。[独立发行](https://github.com/AceDataCloud/SunoMCP/releases)
