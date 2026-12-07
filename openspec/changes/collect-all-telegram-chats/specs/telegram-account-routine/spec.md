# Spec Delta

## Purpose

Allows a user to collect and review Telegram cloud conversations available to their own account, across private chats, groups, channels, and forum topics, with locally stored data and source-linked summaries.

## ADDED Requirements

### Requirement: Local account authorization
The system SHALL authorize as the user's Telegram account with API credentials configured locally and SHALL keep the reusable session private on the user's device.

#### Scenario: First login
- **WHEN** the user starts account login without an authorized local session
- **THEN** the login code and optional two-factor password are requested in the local terminal and the session is saved under the private data directory

#### Scenario: Credentials are missing or invalid
- **WHEN** account login starts without valid API credentials
- **THEN** the command reports which local settings need correction without exposing credential values

### Requirement: Cloud dialog inventory
The system SHALL enumerate cloud dialogs available to the authorized account, including private chats, groups, supergroups, channels, and each forum's topics, without requiring a bot to join those chats.

#### Scenario: User lists dialogs
- **WHEN** the user runs the chat inventory command
- **THEN** the system lists each accessible cloud dialog with its identifier, name, type, and forum-topic names and identifiers where present

#### Scenario: Secret chats are not available
- **WHEN** a dialog is a device-specific Secret Chat or is otherwise unavailable through the cloud API
- **THEN** the system excludes it and explains that it cannot be collected by this account session

### Requirement: History and live message collection
The system SHALL persist available message history within the configured initial lookback and all subsequent new, edited, and deleted cloud-message updates across supported dialog types.

#### Scenario: Initial synchronization
- **WHEN** the collector starts for the first time
- **THEN** it synchronizes messages within the configured lookback for every included dialog and records its per-dialog cursor

#### Scenario: Forum message arrives
- **WHEN** a new or edited message belongs to a forum topic
- **THEN** the stored event retains the group, topic identifier, topic name when available, message identifier, sender, timestamp, and content

#### Scenario: Collection restarts after interruption
- **WHEN** the collector restarts after an interruption
- **THEN** it resumes from persisted per-dialog cursors without duplicating stored messages or claiming complete coverage for gaps

### Requirement: Importance-focused summaries
The Codex workflow SHALL summarize collected messages by dialog and forum topic, prioritizing consequential information and linking every reported item to its source messages.

#### Scenario: Important information is present
- **WHEN** a processing run finds decisions, commitments, deadlines, risks, blockers, requests, or action items
- **THEN** those items appear first with a concise importance reason and source references

#### Scenario: No significant item is found
- **WHEN** a dialog contains no consequential update in the processing window
- **THEN** the report labels it as routine or omits it from the highlights without inventing significance

### Requirement: Approval-gated personal-account replies
The system SHALL prepare replies as drafts and SHALL send only a specifically approved draft from the user's Telegram account.

#### Scenario: Draft targets a forum message
- **WHEN** a reply draft references a message in a forum topic
- **THEN** the draft retains the destination group, topic, and source message identifiers

#### Scenario: User approves a draft
- **WHEN** the user explicitly approves a specific draft
- **THEN** the system sends it through the authorized account session and records the result

#### Scenario: Draft is not approved
- **WHEN** a draft is pending or rejected
- **THEN** the system does not send it

### Requirement: Private local storage
The system SHALL keep API credentials, account sessions, collected content, and reports local and excluded from version control.

#### Scenario: Local data is initialized
- **WHEN** the system creates its session or data directory
- **THEN** it applies owner-only permissions where supported and never prints credentials or session material

#### Scenario: Scheduled processing day
- **WHEN** an automatic processing time occurs
- **THEN** the system processes messages at 08:00 and 14:00 in the configured GMT+3 timezone on weekdays and skips Saturday and Sunday
