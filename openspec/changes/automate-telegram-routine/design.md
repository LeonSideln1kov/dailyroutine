# Design

## Context

The repository is a local Python project with an unfinished Telethon prototype. The user cannot create a Telegram client app and wants a workflow that is easy to clone, run locally, and use with Codex in code mode. See `proposal.md` and `specs/telegram-routine/spec.md` for the purpose and behavior contract.

Telegram Business Bots use a Bot API token and a user-approved Business connection with explicit chat scope. A Telegram login widget alone grants identity data, not chat-message access. The Business Bot route avoids per-user client app credentials, but requires the bot to be enabled for Business and connected by each account owner.

## Goals / Non-Goals

**Goals:**
- Make initial setup a local clone, install, configure bot token, connect chats through Telegram Business settings, and run command sequence.
- Keep the collector separate from Codex analysis: a local process stores authorized business updates; Codex reads them and produces reports and drafts.
- Keep user review before each send; Business Bot sends are associated with the user's account and visibly attributed as sent via the bot.
- Keep user data and tokens local, and provide simple run/status/recovery commands.

**Non-Goals:**
- A hosted multi-tenant service or Telegram login widget for chat-history access.
- User-client/MTProto sessions, `api_id`/`api_hash`, or importing all historical messages through the Business connection.
- Automatic routine replies, recruiter discovery, CV/cover-letter sending, or subscription billing.
- Taking payment for access. Donation support, if added, is optional and separate from the workflow.

## Decisions

1. **Use a Business Bot and Bot API, not Telethon.** Create one bot in BotFather, enable its Business capability, and use a local bot token. Users connect that bot through Telegram's Business settings and choose chat access. A standard bot does not provide equivalent account chat access. Each message send includes the Business connection ID and Telegram identifies it as sent via the bot. Telegram docs: [Business Bot features](https://core.telegram.org/bots/features), [connected Business Bots](https://core.telegram.org/api/bots/connected-business-bots), and [Bot API](https://core.telegram.org/bots/api).

2. **Run a continuous local collector.** Use Bot API long polling so the user does not need a public webhook endpoint. The collector stores business connection changes, incoming business messages, edits, and deletions as durable local events. It must remain running while the computer is on; it does not fetch prior chat history. Keep pending updates deduplicated and report interruptions so collection gaps are visible.

3. **Use Codex itself for interpretation.** A project-level instruction file defines the agent workflow. The collector only retrieves and serializes data; a Codex session or local Codex scheduled task reads the unprocessed event bundle, writes Markdown/JSON reports and reply drafts, then invokes a local import command to commit the processing cursor. No model API key or local model is required.

4. **Schedule analysis separately from collection.** Keep the collector as a persistent local process. Configure two Codex desktop tasks at 08:00 and 14:00 in `Europe/Moscow`; each task processes the collected queue and reports output paths, pending drafts, and errors. The computer and Codex desktop app must be available for these local tasks.

5. **Use per-draft approval and Business sends.** Drafts are stored with chat, source message, business connection, text, and status. Only a specific approved draft can be sent. A send moves to a non-retryable in-progress state before the API request; if delivery is uncertain, it requires manual review rather than automatic resending.

6. **Keep setup simple and private.** Read the bot token from a local environment variable or ignored secrets file; never commit it. Store update queue, reports, drafts, and state in `.data/`, excluded from Git. Provide a `config.yaml` for local preferences; Telegram Business chat selection is the access allowlist.

7. **Donations remain optional.** Do not add a subscription gate or subscription billing. If a donation link is added, make it informational and independent of core access.

## Risks / Trade-offs

- [The Business Bot feature or required rights are unavailable to an account] → Detect missing Business connection/rights and report setup requirements; do not silently fall back to user-client login.
- [Local collector is stopped while messages arrive] → Expose collector heartbeat and Telegram pending-update limits; warn that long outages can create collection gaps.
- [No historical messages are sent when a Business connection is first enabled] → Explain that processing begins with updates received after connection; offer a separate local JSON export importer only as a later scoped enhancement.
- [Business Bot sends appear via the bot] → Disclose this in setup and draft approval so recipients see the account sender with bot attribution.
- [Bot token or local message data leaks] → Store secrets and private files outside tracked source, use restrictive local permissions, and document bot-token revocation/rotation.
- [Incoming messages contain prompt injection] → Treat Telegram content as untrusted data; the agent follows the project workflow only and never sends without per-draft approval.

## Migration Plan

Replace the Telethon client, `api_id`/`api_hash` config, and user session files with Bot API Business updates and a local event queue. Remove obsolete session state from local storage manually after confirming it is no longer needed. Setup then consists of BotFather bot creation/business enablement, local bot-token configuration, connecting the bot to the user's Telegram Business account and selecting chats, starting the collector, and creating the two Codex scheduled tasks. No existing production data needs migration.

## Open Questions

- Which donation destination should be shown, if any? The core workflow does not depend on it and can omit donations until provided.
