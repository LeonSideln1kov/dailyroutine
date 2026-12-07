# Tasks

## 1. Account session and local storage

- [x] 1.1 Add Telethon v1 and load `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` from shell or `.env`; verify missing or malformed credentials produce a safe actionable error.
- [x] 1.2 Add interactive login/logout and owner-only local session storage; verify login prompts stay in the local terminal and session files are ignored by Git.
- [x] 1.3 Add message-oriented SQLite storage and migrate existing Business message events without exposing or deleting their payloads; verify old Business drafts cannot be sent through the user session.

## 2. Dialog inventory and collection

- [x] 2.1 Enumerate private chats, bots, groups, supergroups, and channels from the authorized account; compile the CLI and expose the inventory command. Live account coverage is verified in task 5.1.
- [x] 2.2 Enumerate forum topics and retain topic IDs/names on stored messages; compile the topic inventory and message-bundle paths. Live topic data is verified in task 5.1.
- [x] 2.3 Implement configurable initial history sync and persistent live new/edit/delete collection across supported dialogs; compile the per-dialog cursor and restart-recovery paths. Live collection is verified in task 5.1.
- [x] 2.4 Report Secret Chats and inaccessible dialogs as unsupported or unavailable; verify the inventory never claims complete coverage for them.

## 3. Codex reports and approval-gated sending

- [x] 3.1 Update local Codex instructions and bundle format for chat/topic grouping and importance-ranked, source-linked reports; verify decisions, commitments, deadlines, risks, blockers, requests, and actions are emphasized.
- [x] 3.2 Keep reply drafts tied to user-account chat/topic/source IDs and send through the account only after explicit approval; review command guards and the collector send queue. Live sending is not performed without a specifically approved draft.

## 4. Onboarding and operations

- [x] 4.1 Replace Business Bot onboarding and collector docs with account login, local session security, chat inventory, history lookback, and recovery; verify README commands match the CLI.
- [x] 4.2 Document Secret Chat limitations, Telegram API terms concern, local-only storage, weekday 08:00/14:00 GMT+3 processing, and the requirement to keep collection running; verify the scope is clear before login.
- [x] 4.3 Remove Bot API token requirements and active Business Bot commands from the product CLI; verify CLI help shows only the account-session setup path.

## 5. User account activation

- [x] 5.1 Complete local account authorization and inspect a live inventory; verify expected private chats, groups, channels, and forum topics appear with IDs.
