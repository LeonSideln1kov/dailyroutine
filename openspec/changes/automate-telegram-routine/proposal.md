# Proposal

## Why

People want a simple local workflow that turns selected Telegram conversations into useful reports and reply drafts, without asking each user to create Telegram client app credentials. A Business Bot connection lets the account owner choose chat access while Codex performs the analysis locally in the project workflow.

## What Changes

- Replace user-client login with a Telegram Business Bot integration using a bot token and explicit per-account chat permissions.
- Provide a clone-and-run local setup, a continuously running update collector, and Codex instructions/scheduled tasks for 08:00 and 14:00 in GMT+3.
- Generate source-linked Markdown/JSON reports and reply drafts through the Codex agent; require explicit user approval for every reply.
- Keep tokens, collected messages, reports, and state local and out of version control.
- Do not charge subscriptions. Donations may be offered separately and are not required to use the workflow.
- Exclude recruiter discovery and sending CVs, cover letters, or other application materials from this change.

## Capabilities

### New Capabilities
- `telegram-routine`: Collect messages from user-authorized Telegram Business chats, generate reports and approval-gated reply drafts through Codex, and run on a twice-daily schedule.

### Modified Capabilities
- None.

## Impact

- Replaces Telethon user sessions and `api_id`/`api_hash` configuration with a Telegram Bot API Business connection.
- Adds a local collector process, local state/configuration, Codex workflow instructions, setup/recovery documentation, and Codex scheduled tasks.
- Does not add subscription billing; optional donation information is separate from the core workflow.
