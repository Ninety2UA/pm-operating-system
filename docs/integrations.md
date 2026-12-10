# Optional Integrations

How to connect Perplexity, Slack, Granola and Google Workspace, which skills use each one, and what each needs from you.

PM OS works without any of them. Install the ones you need.

## What each one needs

| Integration | What it adds | In the committed `.mcp.json` | What you do |
|---|---|---|---|
| [Perplexity](#perplexity-ai-powered-research) | Live web research | No | Add the server with your API key |
| [Slack](#slack-team-messaging) | Read and post messages | No | Install the Claude Code plugin |
| [Granola](#granola-meeting-sync) | Meeting notes and transcripts | Yes | Sign in on first use |
| [Google Workspace](#google-workspace-gws-cli) | Gmail, Calendar, Google Slides | No (a CLI, not an MCP server) | Install `gws` and sign in |

To use these servers in Codex CLI, Cursor or Antigravity, configure them in each tool the same way as manager-ai: [Other servers](portability.md#other-servers-perplexity-granola-slack).

## Perplexity (AI-Powered Research)

Powers the research in `/validate-project`, `/competitive-analysis`, `/research-topic`, `/discover-ideas` and `/gtm-plan`, and in the deep-research agent. Without Perplexity, these skills have no access to live web data.

Uses the [official Perplexity MCP server](https://github.com/perplexityai/modelcontextprotocol) (`@perplexity-ai/mcp-server`). It is not in the committed `.mcp.json`, so you add it yourself.

1. Get your API key from the [Perplexity API Portal](https://www.perplexity.ai/account/api/group).
2. Install it with the official [Claude Code install command](https://github.com/perplexityai/modelcontextprotocol#claude-code):

```bash
claude mcp add perplexity --env PERPLEXITY_API_KEY="your_key_here" -- npx -y @perplexity-ai/mcp-server
```

Add `-s user` before `--env` to register it at user scope, so it is available in every Claude Code project, not only the directory where you ran the command.

Available tools:

| Tool | Purpose | Cost | Speed |
|------|---------|------|-------|
| `perplexity_search` | Finding URLs, facts, recent news | ~$0.04 | Fast |
| `perplexity_ask` | Quick AI-answered questions with citations | ~$0.03 | Fast |
| `perplexity_research` | In-depth multi-source investigation | ~$0.40 | 30s+ |
| `perplexity_reason` | Complex analysis with step-by-step logic | ~$0.40 | 30s+ |

## Slack (Team Messaging)

Post standups to channels, read message history, search across workspaces and draft announcements. `/morning`, `/weekly` and `/write` use it.

Install the Claude Code plugin (recommended):

```
/plugin install slack
```

This installs the Slack MCP server and higher-level skills such as `/slack:summarize-channel`, `/slack:find-discussions` and `/slack:standup`.

You sign in through OAuth on first use.

Available tools: `slack_send_message`, `slack_read_channel`, `slack_search_public`, `slack_search_channels`, `slack_read_thread` and more.

## Granola (Meeting Sync)

Syncs meeting notes and transcripts from [Granola](https://granola.ai) into `knowledge/meetings/`. The `/meeting-sync` skill uses it, and `/morning` runs that sync when meeting notes are connected.

Prerequisites:

- Granola desktop app installed
- Granola paid plan (required for MCP access)

The committed `.mcp.json` already registers Granola as an HTTP MCP server at `https://mcp.granola.ai/mcp`. You sign in on first use. See the [Granola MCP setup guide](https://www.granola.ai/blog/granola-mcp) for details.

Run `/meeting-sync` during your morning standup, or anytime, to pull in recent meetings. What it may store, and for how long, is in [Data handling](data-handling.md#knowledgemeetings).

Available tools (after sign-in): `list_meetings`, `get_meetings`, `get_meeting_transcript` (paid plans), `list_meeting_folders` (paid plans), `query_granola_meetings`. The sign-in tools (`authenticate`, `complete_authentication`) show only until the first successful sign-in.

## Google Workspace (gws CLI)

Gmail and Calendar access. `/morning` can read your calendar and email through it, `/meeting-sync` uses it to add email history to People pages, which `/meeting-prep` reads, and `/make-slides` uses it to push a deck to Google Slides.

Source: [github.com/googleworkspace/cli](https://github.com/googleworkspace/cli) (the official Google Workspace CLI).

Install:

```bash
# macOS (Homebrew)
brew install googleworkspace-cli

# npm
npm install -g @googleworkspace/cli

# From source (Cargo)
cargo install --git https://github.com/googleworkspace/cli --locked
```

Authenticate. The first setup needs the [`gcloud` CLI](https://cloud.google.com/sdk/docs/install).

```bash
gws auth setup   # walks through Google Cloud project config (one-time)
gws auth login   # subsequent logins
```

Credentials are encrypted at rest (AES-256-GCM) and stored under `~/.config/gws/`.

Example commands:

```bash
# List recent emails
gws gmail users messages list --params '{"userId": "me", "maxResults": 10}'

# Check today's calendar
gws calendar events list --params '{"calendarId": "primary", "timeMin": "2026-04-06T00:00:00Z", "timeMax": "2026-04-06T23:59:59Z"}'
```

`gws` is a CLI tool, not an MCP server. The assistant calls it through shell commands.
