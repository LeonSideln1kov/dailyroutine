# Design

## Context

The current CLI uses Telegram Bot API long polling for Business updates and stores them in one update queue. This does not expose group/channel dialogs or forum topics. The account API credentials are available locally; the Bot API path is no longer the product direction. See proposal.md and the capability spec for user behavior.

## Goals / Non-Goals

**Goals:**
- Use one local MTProto account session to enumerate and collect accessible cloud dialogs and forum-topic messages.
- Preserve historical Business-collected records and reports while moving new collection to a message-oriented local store.
- Keep initial history volume configurable, resume incremental synchronization, and retain source identifiers for reports and approved replies.
- Support weekday Codex summaries at 08:00 and 14:00 GMT+3, skipping weekends.

**Non-Goals:**
- Collect device-specific Secret Chats, deleted history no longer available from Telegram, or dialogs hidden from the authorized account.
- Join groups or channels as a bot, host credentials/session files remotely, or add an external model API.
- Send any reply without approval of that exact draft.

## Decisions

1. **Use Telethon's stable v1 client for MTProto.** It supports interactive account authorization and dialog/message iteration. Pin the supported major version below 2 to avoid an unreviewed async API migration. The existing Bot API transport is removed from the active CLI because the user no longer wants a bot-based approach.
2. **Persist a dedicated account session under `.data/`.** Read `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` from shell or `.env`, prompt for the login code and 2FA password only in the local terminal, and never serialize them into logs. Set owner-only directory/session permissions and ignore the session path in Git.
3. **Use a message table keyed by `(chat_id, message_id)`.** Store dialog type/title, sender, timestamp, text/caption, raw payload for supported non-text metadata, topic ID/title, edit/delete state, and processing state. Keep per-dialog history cursors so Telegram message IDs from different chats cannot collide.
4. **Bootstrap a bounded history window, then follow live events.** Default the initial lookback to seven days, configurable in `config.yaml`. New messages, edits, and deletions are persisted as they arrive. Flood waits are honored and surfaced; a gap or failed sync is recorded rather than described as complete.
5. **Resolve forum metadata separately.** Enumerate topic names/IDs for forum supergroups and derive topic IDs from message reply metadata. Keep ordinary replies distinct from topic roots so summaries and send drafts target the correct thread.
6. **Keep Codex as the only summarizer.** Export pending messages as a local bundle grouped by dialog and topic. Prompt Codex to rank consequential decisions, deadlines, commitments, risks, blockers, requests, and actions, with source links. Do not call a model API. Telegram's current API terms include AI/ML data-use restrictions; document this unresolved compatibility risk.
7. **Send through the user's account only after per-draft approval.** Use the persisted destination and source message/topic IDs; ask Telegram to send as a reply where supported. Account permissions determine whether a destination can accept a send. Preserve the old Business Bot drafts as unavailable legacy records so they cannot be accidentally sent as the user.
8. **Migrate existing local records without deleting them.** Convert collected Business message payloads into the new message table when the new schema initializes. Preserve reports. Mark existing Business-connection drafts as legacy/unavailable; do not resend them through the account session.

## Risks / Trade-offs

- [The account session can authorize access to private dialogs] → Keep it only in the ignored local data directory, restrict permissions, never reveal session contents, and document revocation through Telegram's official device/session settings.
- [The initial sync may be large or flood-limited] → Use a configurable default lookback, persist progress per dialog, honor Telegram flood waits, and report incomplete chats.
- [Some dialogs are inaccessible or not cloud-backed, including Secret Chats] → Enumerate only what this authorized session can access and make exclusions explicit in status and docs.
- [Telegram API terms may restrict AI processing of collected content] → State the current terms concern in setup documentation; do not claim Telegram has approved the workflow.
- [Sending via a user session has different permissions and attribution from a Business Bot] → Require explicit approval and surface sender identity and destination before approval/send.

## Migration Plan

1. Add the user-session collector and message-oriented schema while retaining the existing local database.
2. On initialization, convert old Business message events and make old Business drafts non-sendable; preserve historical reports.
3. Replace Business Bot setup/collector commands and documentation with user-account login, chat inventory, collection, and approved account sends.
4. Rollback by reverting code; local message rows and old data remain in `.data/`. Revoke the account session from Telegram settings if needed.
