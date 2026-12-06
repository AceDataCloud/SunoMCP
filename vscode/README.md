# Suno MCP

Suno music generation by Ace Data Cloud — songs, lyrics, covers and task results in VS Code Chat.

[简体中文](https://github.com/AceDataCloud/SunoMCP/blob/main/vscode/README.zh-CN.md)

## Setup

1. Install [Suno MCP](https://marketplace.visualstudio.com/items?itemName=acedatacloud.mcp-suno) from publisher **acedatacloud** in VS Code 1.101 or later.
2. Open [Applications](https://platform.acedata.cloud/console/applications?utm_source=vscode&utm_medium=referral&utm_campaign=evergreen) and sign in. On **General application**, choose **Create API Key** if you have no key, then use **① Copy**. For a separate key, select **② Manage Keys → Create**.

   ![Copy the masked application key or open Manage Keys](https://raw.githubusercontent.com/AceDataCloud/NanoBananaDify/2522b2f57210597af2db866445319334a1677a23/_assets/tutorial/get-api-key-en.png)

3. In the Command Palette, run **Suno MCP: Set Ace Data Cloud API Key** and paste the raw api key. VS Code stores it in SecretStorage.
4. In **Chat → Agent**, choose a tool-capable model. Open **Configure Tools**, enable **Suno MCP**, and ask: “Call `suno_list_models`.” List the Suno song models and their input limits.

Check pricing before generating. If a request returns a task ID, keep it and query that same task for the result.

[Documentation](https://platform.acedata.cloud/documents/suno-mcp?utm_source=vscode&utm_medium=referral&utm_campaign=evergreen)

## Tools

Start with `suno_list_models`.

<details>
<summary>All 48 tools</summary>

| Tool | Purpose |
|---|---|
| `suno_add_stem` | Generate a selected instrument or voice stem for an existing audio. Poll suno_get_task. |
| `suno_adjust_speed` | Adjust audio playback speed, optionally preserving pitch. Poll the returned task ID. |
| `suno_all_stems_music` | Separate a song into all individual stems (vocals, bass, drums, other instruments). |
| `suno_archive_custom_model` | Archive a custom music model so it can no longer be used. |
| `suno_check_audio_availability` | Check audio or persona availability synchronously with exactly one ID. A private cloned persona can return available=false when its owning account is offline; unknown availability is an error. A positive check does not guarantee later processing. Requires an API token; currently costs no Credits. |
| `suno_concat_music` | Concatenate extended song segments into a single complete audio file. |
| `suno_cover_music` | Create a cover or remix version of an existing song in a different style. |
| `suno_create_custom_model` | Create a reusable custom music model from authorized audio examples. |
| `suno_create_persona` | Create a new artist persona from an existing audio's vocal style. |
| `suno_create_voice` | Create a custom voice persona from an external audio URL. |
| `suno_delete_persona` | Delete a saved artist persona. |
| `suno_extend_music` | Extend an existing song from a specific timestamp with new lyrics. |
| `suno_extract_stem` | Extract a selected stem and its complementary remainder. Preserve both returned pairs. |
| `suno_extract_vocals` | Extract the vocal track from a generated song (stem separation). |
| `suno_generate_custom_music` | Generate AI music with full control over lyrics, title, and style (Custom Mode). |
| `suno_generate_inspo` | Generate brand-new music inspired by 1 to 4 reference audios (Suno Inspo / 灵感创作). |
| `suno_generate_lyrics` | Generate song lyrics from a text prompt. |
| `suno_generate_music` | Generate AI music from a text prompt using Suno's Inspiration Mode. |
| `suno_generate_sound` | Create a one-shot or looping sound effect. Optional bpm and musical key guide the result. |
| `suno_generate_with_custom_model` | Generate with a ready custom model, including instrumental or automatic lyrics. |
| `suno_generate_with_persona` | Generate music using a saved artist persona for consistent vocal style. |
| `suno_generate_with_persona_vox` | Generate music using a saved artist persona with VOX-specific consistency. |
| `suno_get_custom_model` | Retrieve a single custom music model by ID. |
| `suno_get_lyric_format_guide` | Get guidance on formatting lyrics for Suno music generation. |
| `suno_get_midi` | Get MIDI data extracted from a generated song. |
| `suno_get_mp3` | Get the MP3 format of a generated song. |
| `suno_get_mp4` | Get an MP4 video version of a generated song. |
| `suno_get_task` | Query the status and result of a music generation task. |
| `suno_get_tasks_batch` | Query multiple music generation tasks at once. |
| `suno_get_timing` | Get timing and subtitle data for a generated song. |
| `suno_get_wav` | Get the lossless WAV format of a generated song. |
| `suno_list_actions` | List all available Suno API actions and corresponding tools. |
| `suno_list_custom_models` | List custom music models for the current Suno application. |
| `suno_list_models` | List the Suno song models and their input limits. |
| `suno_list_personas` | List all saved artist personas for a user. |
| `suno_manage_project` | Create, retrieve, save, upload, add/generate/replace tracks, commit, remove, or render a project. |
| `suno_mashup_lyrics` | Generate mashup lyrics by combining two sets of lyrics. |
| `suno_mashup_music` | Create a musical mashup by blending multiple songs together. |
| `suno_optimize_style` | Optimize a music style description for better generation results. |
| `suno_overpainting` | Add AI-generated vocals to uploaded instrumental audio. |
| `suno_remaster_music` | Remaster an existing song to improve audio quality. |
| `suno_replace_section` | Replace a specific time range in a song with new generated content. |
| `suno_samples_music` | Add AI-generated samples to uploaded audio. |
| `suno_stems_music` | Separate a song into individual stems (vocals and instruments). |
| `suno_underpainting` | Add AI-generated accompaniment/instrumental background to uploaded audio. |
| `suno_upload_audio` | Upload external audio for use in subsequent operations. |
| `suno_upload_cover` | Create an AI cover of an uploaded audio (your own music). |
| `suno_upload_extend` | Extend an uploaded audio (your own music) with new AI-generated content. |

</details>

### Alternative: manual `mcp.json`

Use **MCP: Open User Configuration** or a workspace's `.vscode/mcp.json` instead of enabling the same server twice.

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
