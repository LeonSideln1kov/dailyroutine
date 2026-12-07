# Tasks

## 1. Local project setup

- [x] 1.1 Replace Telethon with a Python Bot API client dependency and CLI entry point; verify `routine --help` exposes setup, collector, status, report, and draft commands.
- [x] 1.2 Add config validation for timezone and report preferences; verify invalid settings give actionable local errors.
- [x] 1.3 Add token loading from environment/ignored local secrets and Git ignore rules for tokens, update queue, database, reports, and drafts; verify private files are ignored.

## 2. Business connection collector

- [x] 2.1 Implement Bot API Business setup/status handling for `business_connection` updates; verify status displays connection ID, enabled state, and permitted rights without exposing the bot token.
- [x] 2.2 Implement persistent long polling for business messages, edits, deletions, and connection changes; verify received updates are locally stored and duplicate update IDs are ignored.
- [x] 2.3 Enforce Telegram's enabled Business connection scope; verify messages tied to disabled or unknown connections are discarded without storing their text.
- [x] 2.4 Add collector heartbeat, shutdown/restart recovery, and queue status; verify interruptions are reported and already persisted updates remain available.

## 3. Codex reports and reply approval

- [x] 3.1 Add project-level Codex workflow instructions for reading queued updates and producing source-linked Markdown/JSON reports; verify the output format includes summaries, decisions, action items, questions, and sources.
- [x] 3.2 Add transactional report import and update processing cursors only after report/drafts are saved; verify a failed import leaves events queued for retry.
- [x] 3.3 Add persistent reply draft review, edit, approve, and reject commands; verify drafts always show target account/chat and source-message context.
- [x] 3.4 Implement Business Bot sends only for individually approved drafts, with receipts and duplicate/uncertain-delivery protection; verify unapproved or rejected drafts cannot be sent.

## 4. Clone-and-run onboarding

- [x] 4.1 Document clone, install, BotFather Business enablement, token setup, account connection/chat selection, collector startup, and recovery; verify each command matches the CLI.
- [x] 4.2 Document the limitations: no old-history backfill, visible “via bot” attribution, local collector must stay running, and Business permissions are required; verify setup explains these before account connection.
- [x] 4.3 Add an optional donation-link configuration that is absent by default and never gates features; verify the workflow works with no donation destination configured.

## 5. Codex schedule and end-to-end operation

- [x] 5.1 Configure two local Codex scheduled tasks at 08:00 and 14:00 in `Europe/Moscow`, invoking the project workflow; verify both tasks target this project and show the intended schedule.
- [ ] 5.2 Perform an end-to-end run with one connected test chat: collect a Business message, generate/import its report and draft, approve one draft, and confirm Telegram's send receipt and via-bot attribution.
