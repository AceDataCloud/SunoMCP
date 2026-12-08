# Suno

![Suno](assets/icon.png)

在音频素材进入项目之前，用本地 PCM WAV 检查器验证声道数、采样率、时长及文件完整性。也可通过 Ace 获取已有 Suno 任务的音频。[English](README.md)

```sh
copilot plugin marketplace add AceDataCloud/MCPs
copilot plugin install suno@acedatacloud
```

安装后，让 Copilot 按 8 kHz、单声道、最长 120 毫秒验证插件自带的提示音，再改为双声道要求查看失败原因。该示例只需 Python 3.10+，可以离线执行。实际项目中可换成自己的播放器要求和本地 WAV。[可运行示例](skills/suno-music/SKILL.md)

使用 Suno 工具时，安装 [uv](https://docs.astral.sh/uv/)，在启动 Copilot 的私有环境设置应用密钥 `ACEDATACLOUD_SUNO_API_TOKEN`。用 `suno_list_models` 查看选项，用原任务 ID 查回已有结果。用户要求生成新曲时才调用生成工具并按账号计费。[应用密钥](https://platform.acedata.cloud/console/applications)

本插件由 Ace Data Cloud 维护。[隐私政策](https://platform.acedata.cloud/privacy) · [支持](mailto:support@acedata.cloud)

运行 `copilot plugin list` 查看已安装的旧 ID。若为 `suno-by-ace-data-cloud@acedatacloud-suno-copilot` 或 `suno-by-ace-data-cloud@ace-data-cloud`，使用 `copilot plugin uninstall` 加该 ID 卸载。保留原环境密钥，再按上面的命令安装 `suno@acedatacloud`。运行 `copilot mcp list` 核对只有一个 `ace-suno` 连接。

也可单独添加 `AceDataCloud/SunoMCP` 市场，再安装 `suno@acedatacloud-suno-copilot`。同一配置选一个来源即可。[独立发行](https://github.com/AceDataCloud/SunoMCP/releases)
