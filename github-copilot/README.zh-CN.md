# GitHub Copilot 的 Suno 插件

在音频素材进入项目之前，用本地 PCM WAV 检查器验证声道数、采样率、时长及文件完整性。也可通过 Ace 获取已有 Suno 任务的音频。[English](README.md)

```sh
copilot plugin marketplace add AceDataCloud/SunoMCP
copilot plugin install suno-by-ace-data-cloud@acedatacloud-suno-copilot
```

安装后，让 Copilot 按 8 kHz、单声道、最长 120 毫秒验证插件自带的提示音，再改为双声道要求查看失败原因。该示例只需 Python 3.10+，可以离线执行。实际项目中可换成自己的播放器要求和本地 WAV。[可运行示例](skills/suno-music/SKILL.md)

使用 Suno 工具时，安装 [uv](https://docs.astral.sh/uv/)，在启动 Copilot 的私有环境设置应用密钥 `ACEDATACLOUD_SUNO_API_TOKEN`。用 `suno_list_models` 查看选项，用原任务 ID 查回已有结果。用户要求生成新曲时才调用生成工具并按账号计费。[应用密钥](https://platform.acedata.cloud/console/applications)

从旧市场迁移时，先卸载 `suno-by-ace-data-cloud@ace-data-cloud`，保留环境中的密钥，再运行上面的安装命令。用 `copilot plugin list` 和 `copilot mcp list` 核对一个 Suno 插件和一个 `ace-suno` 连接。
