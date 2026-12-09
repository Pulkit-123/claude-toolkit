# gemini-second-opinion

**Lets Claude Code ask other AI models for a critique of its plan, and nudges it to ask when it is stuck.**

![Claude drafts a plan, asks another model, gets a critique and weighs it; a claim to verify, never an authority](../../docs/assets/gemini-second-opinion/second-opinion-flow.png)

| At a glance | |
|---|---|
| For | Claude Code users who want an independent review of plans, or help when stuck |
| Type | Plugin (install with /plugin) |
| Works on | macOS: tested (see below) · Windows: fixed for Windows, not tested on Windows |
| Needs | Claude Code (recent), uv, and a free Gemini API key |
| Version | 0.5.0 |

**Warning: this plugin sends prompts to outside services.** See "What leaves your computer" below before using it.

## What it does
- Lets Claude ask Gemini, and optionally Mistral, Groq, Cohere, Cloudflare Workers AI and OpenRouter free models, to critique a plan.
- `multi_angle_review` sends the plan to every provider you gave a key.
- After 3 failures in a row of the same command or file edit, a hook reminds Claude to ask Gemini.
- Provides 14 tools through an MCP server.
- Keeps feedback logs and the hook's counter on your computer only.

## See it work
Claude drafts a plan, asks another model, and weighs the critique. The reply is a claim to verify, never an authority.

![Claude drafts a plan, asks another model, gets a critique and weighs it; a claim to verify, never an authority](../../docs/assets/gemini-second-opinion/second-opinion-flow.png)

Ask Claude: "Use ask_gemini to review this plan: store user sessions in a global variable." Success is a critique coming back. If you see "GEMINI_API_KEY is not set", the key field is empty.

## How it works
1. You install the plugin and type your keys into its configuration dialog.
2. Claude Code starts the MCP server with `uv`, which fetches Python 3.11+ and the packages.
3. Claude calls a tool such as `ask_gemini`, which sends the prompt to that provider.
4. The critique comes back and Claude weighs it.
5. A hook counts repeated failures and reminds Claude to ask Gemini after 3 in a row.

## Works on

| System | Status |
|---|---|
| macOS | tested: installs, MCP server connects and lists its tools, hook commands run (no real keys, so no live model call in this packaged form). The author uses the same code day to day from its source folder |
| Windows | fixed for Windows, not tested on Windows |

## You need

**Claude Code** (recent version; tested with 2.1.234) and **uv** (free). uv fetches Python 3.11+ and the packages by itself.

1. macOS: `brew install uv`, or `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Windows (PowerShell): `winget install --id=astral-sh.uv -e`
3. Close and reopen the terminal and Claude Code, then run `uv --version`.

([uv install page](https://docs.astral.sh/uv/getting-started/installation/))

### What leaves your computer
Whatever Claude puts in a review request: plans, code snippets, error messages, file paths. `multi_angle_review` sends the plan to **every** provider you gave a key. Do not use it on secrets, private or client material unless the provider's terms allow it. Provider terms below were read on 2026-12-08 and can change.

| Provider | Your data | Cost and limits |
|---|---|---|
| Gemini | Free tier: Google uses it to improve products, and human reviewers may read it; Google says not to send confidential or personal data. Paid: not used to improve products. In the EEA, UK and Switzerland the paid data terms apply to free use too. 18+ only ([terms](https://aistudio.google.com/docs/terms)) | Free tier exists; see your limits in AI Studio |
| Mistral | Used for training unless you opt out: Admin panel, Privacy, turn off "Data usage for improving our services" ([help](https://help.mistral.ai/en/articles/455207)) | **Not free for API calls:** Free mode lets you create a key, but calls fail (HTTP 402) without pay-as-you-go credit or a Pro, Education or Team plan ([docs](https://docs.mistral.ai/admin/billing-usage/usage-limits)) |
| Groq | No training without your permission; not retained by default, but may be logged up to 30 days for reliability or abuse. Zero Data Retention switch in Data Controls ([data](https://console.groq.com/docs/your-data), [agreement](https://console.groq.com/docs/legal/services-agreement)) | Free use is rate limited; published table shows e.g. 30 requests a minute, 1,000 a day per model ([limits](https://console.groq.com/docs/rate-limits)) |
| Cohere | Trial keys fall under the general Terms and Privacy Policy, so assume it may be used for training; look for Settings, Data Controls to opt out (not verified for trial accounts). **Cohere's terms forbid personal, family or household use** ([policy](https://cohere.com/data-usage-policy), [terms](https://cohere.com/terms-of-use)) | Trial: 1,000 calls a month, 20 chat requests a minute ([limits](https://docs.cohere.com/docs/rate-limits)) |
| Cloudflare | Not used for training; not retained after it is no longer needed ([data](https://developers.cloudflare.com/workers-ai/platform/data-usage/)) | 10,000 neurons a day free, reset 00:00 UTC ([pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)) |
| OpenRouter | Free model providers may log or train on it; OpenRouter's own policy also applies. Controls at openrouter.ai/settings/privacy (stricter settings can leave no free model) ([logging](https://openrouter.ai/docs/guides/privacy/provider-logging)) | Only `:free` models are called: 20 a minute; 50 a day, or 1,000 after buying 10 credits ([limits](https://openrouter.ai/docs/api/reference/limits)) |

### API keys
Only Gemini is required (plan critique and the stuck reminder use it). Add any others you want.
**Type each key only into Claude Code's plugin configuration dialog.** Never paste a key into the chat or a file.

**Gemini (required)**
1. Open <https://aistudio.google.com/apikey> and sign in with a Google account; accept the terms.
2. Use the key AI Studio made for you, or click **Create API key**. (Existing Google Cloud users may first need Projects, Import projects.)
3. Copy it into "Gemini API Key".

**Mistral (optional, see cost above)**
1. Open <https://console.mistral.ai/api-keys> and sign up or sign in.
2. Create a new key and copy it at once (shown only once).
3. Enable pay-as-you-go or a plan with API usage, otherwise calls fail.

**Groq (optional)**
1. Open <https://console.groq.com/keys> and sign in.
2. Create an API key and copy it.

**Cohere (optional)**
1. Open <https://dashboard.cohere.com/api-keys> and sign up.
2. Copy the trial key.

**Cloudflare (optional, needs both values)**
1. In the Cloudflare dashboard open **Workers AI**, then **Use REST API**.
2. **Create a Workers AI API Token**, **Create API Token**, and copy it.
3. Copy the **Account ID** from the same page. ([steps](https://developers.cloudflare.com/workers-ai/get-started/rest-api/))

**OpenRouter (optional)**
1. Open <https://openrouter.ai/settings/keys> and sign in.
2. Create a key and copy it.

### Add or change a key later
Run `/plugin configure gemini-second-opinion@claude-toolkit` (or `/plugin`, Installed, gemini-second-opinion, **Configure options**), then `/reload-plugins` or restart Claude Code. Fields you do not use stay empty. Claude Code keeps these values in the system's secure credential store.

## Set up

Paste into your Claude Code:

> Help me set up the gemini-second-opinion plugin from the claude-toolkit repo. Read its README first and tell me what data it sends to which services. Check `uv --version`; if uv is missing, show me the install command and ask before running it. Then have me run `/plugin marketplace add Pulkit-123/claude-toolkit` and `/plugin install gemini-second-opinion@claude-toolkit`. Walk me through creating a Gemini key (required) and ask which optional providers I want. I will type keys only into the plugin configuration dialog; never ask me to paste one into chat, and never write one to a file or command. Ask before changing any settings. Then run the "Check it works" steps.

Upgrading from 0.4.0: update the plugin and restart. The old `venv` folder in the plugin's data directory is no longer used.

## Check it works
1. Restart Claude Code and run `/mcp`. Success: `gemini-second-opinion` is **connected** with 14 tools. (From a terminal: `claude mcp list`.)
2. Ask: "Use ask_gemini to review this plan: store user sessions in a global variable." Success: a critique comes back. "GEMINI_API_KEY is not set" means the key field is empty.
3. Optional, from this plugin's folder: `uv run --no-project tests/test_hook.py` ends in `OK`.

The first start downloads packages. If `/mcp` shows it failed, wait a minute and choose **Reconnect**, or start once with a longer limit (macOS: `MCP_TIMEOUT=120000 claude`; PowerShell: `$env:MCP_TIMEOUT=120000; claude`).
If it says `uv` is not found, restart Claude Code (and the terminal) so it picks up the new PATH.

Feedback logs and the hook's counter stay on your computer, under `~/.claude/plugins/data/`.

## Quick reference

| Tool | Use |
|---|---|
| `ask_gemini`, `ask_mistral`, `ask_groq`, `ask_cohere`, `ask_cloudflare`, `ask_openrouter` | ask one provider about a problem |
| `multi_angle_review` | send a plan to every provider you gave a key |
| `critique_plan`, `continue_plan_review` | critique a plan, then continue a pending review |
| `track_event`, `reset_tracking` | count repeated failures or edits (used by the hook) |
| `record_decision`, `flush_decision_batch` | batch decisions |
| `log_feedback` | write feedback to a log on your computer |

Commands: `/plugin marketplace add Pulkit-123/claude-toolkit`, `/plugin install gemini-second-opinion@claude-toolkit`, `/plugin configure gemini-second-opinion@claude-toolkit`, `/mcp`.

## If something breaks
See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.
