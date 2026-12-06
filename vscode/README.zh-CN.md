# Suno MCP

在 VS Code Chat 中生成歌曲、处理音轨并查询已有任务。

[English](https://github.com/AceDataCloud/SunoMCP/blob/main/vscode/README.md)

## 安装与使用

1. 在 VS Code 1.101 或更高版本中，从发布者 **acedatacloud** 安装 [Suno MCP](https://marketplace.visualstudio.com/items?itemName=acedatacloud.mcp-suno)。
2. 登录[我的应用](https://platform.acedata.cloud/console/applications?utm_source=vscode&utm_medium=referral&utm_campaign=evergreen)，打开通用应用。没有密钥时先创建 API Key，再点图中 **① 复制**。如需独立密钥，点 **② 管理密钥 → 创建**。

   ![Copy the masked application key or open Manage Keys](https://raw.githubusercontent.com/AceDataCloud/NanoBananaDify/2522b2f57210597af2db866445319334a1677a23/_assets/tutorial/get-api-key-en.png)

3. 从命令面板运行 **Suno MCP: Set Ace Data Cloud API Key**，粘贴裸 Key；VS Code 使用 SecretStorage 保存。
4. 在 **Chat → Agent** 中选择支持工具的模型，打开 **Configure Tools**，启用 **Suno MCP**，请它只调用 `suno_list_models` 查看支持的模型。

生成前核对价格。提交一次后保存原任务 ID，用它查询结果。

[服务指南与用量说明](https://platform.acedata.cloud/documents/suno-mcp?utm_source=vscode&utm_medium=referral&utm_campaign=evergreen)

## 工具

先使用 `suno_list_models`。

<details>
<summary>全部 48 个工具</summary>

| 工具 | 用途 |
|---|---|
| `suno_add_stem` | 为已有音乐添加分轨。 |
| `suno_adjust_speed` | 调整音频速度。 |
| `suno_all_stems_music` | 分离并导出全部分轨。 |
| `suno_archive_custom_model` | 归档自己的自定义模型。 |
| `suno_check_audio_availability` | 检查音频是否可用。 |
| `suno_concat_music` | 拼接音乐片段。 |
| `suno_cover_music` | 为已有歌曲生成翻唱。 |
| `suno_create_custom_model` | 创建自定义音乐模型。 |
| `suno_create_persona` | 创建音乐人设。 |
| `suno_create_voice` | 创建自定义声音。 |
| `suno_delete_persona` | 删除指定的人设。 |
| `suno_extend_music` | 续写已有音乐。 |
| `suno_extract_stem` | 提取指定分轨。 |
| `suno_extract_vocals` | 分离人声。 |
| `suno_generate_custom_music` | 按自定义歌词和风格生成音乐。 |
| `suno_generate_inspo` | 使用灵感素材生成音乐。 |
| `suno_generate_lyrics` | 生成歌词。 |
| `suno_generate_music` | 从描述生成音乐。 |
| `suno_generate_sound` | 生成声音片段。 |
| `suno_generate_with_custom_model` | 使用自定义模型生成音乐。 |
| `suno_generate_with_persona` | 使用已保存的人设生成音乐。 |
| `suno_generate_with_persona_vox` | 使用人设声音生成音乐。 |
| `suno_get_custom_model` | 查看指定自定义模型。 |
| `suno_get_lyric_format_guide` | 查看歌词格式指南。 |
| `suno_get_midi` | 获取 MIDI 文件。 |
| `suno_get_mp3` | 获取 MP3 音频。 |
| `suno_get_mp4` | 获取 MP4 视频。 |
| `suno_get_task` | 查询原任务的状态和结果。 |
| `suno_get_tasks_batch` | 批量查询原任务。 |
| `suno_get_timing` | 获取歌词时间信息。 |
| `suno_get_wav` | 获取 WAV 音频。 |
| `suno_list_actions` | 列出支持的操作。 |
| `suno_list_custom_models` | 列出当前应用的自定义模型。 |
| `suno_list_models` | 查看当前支持的音乐模型。 |
| `suno_list_personas` | 列出已有的人设。 |
| `suno_manage_project` | 管理音乐项目。 |
| `suno_mashup_lyrics` | 混合歌词。 |
| `suno_mashup_music` | 混合已有音乐。 |
| `suno_optimize_style` | 优化音乐风格描述。 |
| `suno_overpainting` | 在已有音轨上补充指定内容。 |
| `suno_remaster_music` | 重制已有音乐。 |
| `suno_replace_section` | 替换歌曲的指定片段。 |
| `suno_samples_music` | 生成音乐采样。 |
| `suno_stems_music` | 分离音乐分轨。 |
| `suno_underpainting` | 为已有音乐补充底层音轨。 |
| `suno_upload_audio` | 上传音频素材。 |
| `suno_upload_cover` | 基于上传的音频生成翻唱。 |
| `suno_upload_extend` | 续写上传的音频。 |

</details>

### 手动配置 `mcp.json`

使用 **MCP: Open User Configuration** 或工作区中的 `.vscode/mcp.json`。同一服务只注册一次。

```json
{
  "servers": {
    "suno": {
      "type": "http",
      "url": "https://suno.mcp.acedata.cloud/mcp",
      "headers": {
        "Authorization": "Bearer ${input:acedatacloud_api_token}"
      }
    }
  },
  "inputs": [
    {
      "type": "promptString",
      "id": "acedatacloud_api_token",
      "description": "Ace Data Cloud API Key",
      "password": true
    }
  ]
}
```
