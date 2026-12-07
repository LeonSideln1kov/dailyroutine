# Proposal

## Why

The Business Bot only sees selected private chats and cannot read group, channel, or forum-topic conversations unless added to those chats. The user has API credentials and wants a local, account-authenticated collector that can organize all Telegram dialog types they can access and produce focused, source-linked summaries.

## What Changes

- Add user-account authorization with API credentials from `.env` and a locally stored Telegram session.
- **BREAKING** Replace the Business Bot collector and sends with account-session collection and sends; bot tokens and bot membership are no longer part of setup.
- Enumerate accessible private chats, groups, supergroups, channels, and forum topics, and collect their available history and new messages.
- Let the user include or exclude dialogs locally; never require adding a bot to a group or channel.
- Extend reports to emphasize consequential decisions, deadlines, commitments, risks, and action items while retaining topic and source-message references.
- Preserve approval-gated reply drafts; sending from the user's account requires explicit approval for each draft.
- Keep account sessions, credentials, collected messages, and reports local and excluded from Git.

## Capabilities

### New Capabilities

- `telegram-account-routine`: Authenticate as the user's Telegram account, enumerate and collect accessible dialog types including forum topics, and prepare local reports and approval-gated replies.

### Modified Capabilities

- None.

## Impact

- Replaces the Telegram Bot API collector with a Telegram MTProto client dependency and user-session login/collector commands.
- Extends local persistence and Codex instructions to represent dialog types and forum topics.
- Changes the primary send identity from Business Bot attribution to the user's account.
- Telegram's API terms include restrictions related to AI/ML use of platform data; the user should confirm their intended analysis workflow is permitted.
