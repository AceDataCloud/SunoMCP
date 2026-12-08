# Suno by Ace Data Cloud for Langflow

Install just the Suno Generate and Retrieve Task nodes. This service package
does not install the full Ace bundle or register a chat model provider.
## 1. Install the nodes

Install the published package in the same Python environment as Langflow (1.12.5 or later):

```bash
python -m pip install "lfx-acedatacloud-suno==0.1.12"
lfx extension list
langflow run
```

Restart an existing server. Open **Components → Suno by Ace Data Cloud** or search **Suno**.

## 2. Create and copy your application API key

1. Register or sign in at [Ace Data Cloud → Applications](https://platform.acedata.cloud/console/applications?utm_source=pypi&utm_medium=referral&utm_campaign=evergreen).
   Open **General application**. A general-application key uses your account's enabled
   services; a service-specific application key is limited to that service.
2. Copy the existing API Key with the copy icon, or choose **Manage Keys → Create**
   to make a dedicated key, for example `Langflow Suno`.
3. Set the key's expiration, usage limit and **Allowed APIs** as needed. If you
   restrict Allowed APIs, include both `/suno/audios` and `/suno/tasks`
   so Generate and Retrieve Task can both work. Click **Create**, return to the
   key list or application card, and copy the token.
4. Confirm Suno service access, [current price and balance](https://platform.acedata.cloud/models?utm_source=pypi&utm_medium=referral&utm_campaign=evergreen)
   before a paid run. Copy only the raw token, without `Bearer ` or quotes.
   Use an application API key, not an account-management token.

![Copy the API key or open Manage Keys](https://raw.githubusercontent.com/AceDataCloud/ModelProviderLangflow/v0.1.11/_assets/tutorial/get-api-key-en.png)

## 3. Save a private Credential in Langflow

Open **Settings → Global Variables → Add New**. Set **Type** to **Credential**,
**Name** to `ACEDATACLOUD_API_KEY`, paste the token into **Value**, and choose
**Save Variable**. On **both Generate and Retrieve Task**, click the globe icon
next to **Ace Data Cloud API key** and select `ACEDATACLOUD_API_KEY`.
Confirm the binding survives a reload. Keep the token out of prompts, screenshots
and exported flow JSON; inspect exports for literal secrets before sharing.
Revoke a temporary or exposed key under **Manage Keys**, then update the saved
Credential if you replace it.

![Create a Credential before entering a key](https://raw.githubusercontent.com/AceDataCloud/ModelProviderLangflow/v0.1.11/_assets/tutorial/17-create-credential.png)

## 4. Run and check the result

Generate submits once; Retrieve Task only queries the original task. API usage
is paid according to current service prices; installing this extension is free.
Use the retrieve-only flow with the original task ID while a task is pending;
do not rerun Generate just to check progress. Compare the task or trace with
[Usage History](https://platform.acedata.cloud/console/usages?utm_source=pypi&utm_medium=referral&utm_campaign=evergreen). Charges are in Credits.
See the [English guide](https://github.com/AceDataCloud/ModelProviderLangflow/blob/v0.1.11/guides/suno.md)
and [Chinese guide](https://github.com/AceDataCloud/ModelProviderLangflow/blob/v0.1.11/guides/suno_zh_CN.md)
for first-run inputs and troubleshooting. For 401/403, check the copied key,
expiry, limits, both allowed routes, service access and balance.

## Packaging and saved flows

The wheel includes no-key generation and retrieve-only flow JSON under
`lfx_acedatacloud_suno/examples/`; use these with this service package. Aggregate examples
retain `ext:ace_data_cloud:*` IDs and require the aggregate installation.
This package uses `ext:ace_suno:<Class>@official` IDs. Uninstalling this wheel leaves other installed extensions intact.

## Source and releases

Edit `suno/langflow/` in [MCPs](https://github.com/AceDataCloud/MCPs/tree/main/suno/langflow). This directory is mirrored to [SunoMCP](https://github.com/AceDataCloud/SunoMCP/tree/main/langflow). Build from this directory with `python -m build`. For an Agent using MCP Tools, connect the [hosted MCP server](https://suno.mcp.acedata.cloud/mcp).
