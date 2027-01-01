# Privacy

This plugin runs inside the FastGPT Plugin service. It sends the selected workflow inputs and application API key over HTTPS to api.acedata.cloud for music generation, style refinement, lyric generation, or vocal clip extraction. Task lookup sends the existing task IDs and the same key. The plugin has no separate telemetry endpoint or persistent storage.

FastGPT stores the key through its plugin secret configuration. Do not put keys in prompts, workflow exports, screenshots, or support requests. Request records follow the [Ace Data Cloud privacy terms](https://platform.acedata.cloud/privacy).
