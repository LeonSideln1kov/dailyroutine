# Spec Delta

## Purpose

This capability collects messages from chats the user authorizes through a Telegram Business Bot connection, organizes them into reports using Codex, and prepares replies for approval.

## ADDED Requirements

### Requirement: Explicit Business chat access
The system SHALL process only chats enabled for the user's active Telegram Business Bot connection and SHALL honor changes or revocation of that connection.

#### Scenario: Business connection grants selected chats
- **WHEN** the user connects the Business Bot and selects chats
- **THEN** the system collects updates only for chats made available by that connection

#### Scenario: Business connection is revoked or narrowed
- **WHEN** Telegram reports that the connection or a chat permission is disabled
- **THEN** the system stops collecting from the revoked scope and records the permission change

### Requirement: Continuous local update collection
The system SHALL collect supported incoming Business Bot updates while the local collector is running and persist them for later Codex processing.

#### Scenario: New authorized message arrives
- **WHEN** Telegram delivers a new business message for an authorized chat
- **THEN** the collector stores its chat, message, sender, timestamp, text, and business connection reference locally

#### Scenario: Collector is stopped or disconnected
- **WHEN** the collector cannot receive updates
- **THEN** it reports its unavailable state and SHALL NOT claim that uncollected messages were processed

### Requirement: Twice-daily Codex processing
The system SHALL process collected messages daily at 08:00 and 14:00 in the configured GMT+3 timezone using the Codex agent, without a separate model API or local inference model.

#### Scenario: Scheduled run processes updates
- **WHEN** a scheduled Codex task runs
- **THEN** it processes the unprocessed locally stored updates and writes its outputs to the project data directory

#### Scenario: No updates are pending
- **WHEN** a scheduled run finds no unprocessed messages
- **THEN** it records a successful empty run without inventing report content

### Requirement: Structured source-linked reports
The Codex agent SHALL create a Markdown report and machine-readable JSON report from collected messages, grouped by chat and linked to source messages when Telegram provides identifiers.

#### Scenario: Messages contain reportable information
- **WHEN** a run processes stored messages
- **THEN** its report includes summary, decisions, action items, open questions, and source references without inventing facts

### Requirement: Approval-gated replies
The system SHALL prepare reply drafts for user review and SHALL NOT send a draft until the user explicitly approves that specific draft.

#### Scenario: Draft is prepared
- **WHEN** a message in an authorized chat needs a response
- **THEN** the agent stores a draft with its target chat and source message

#### Scenario: User approves a draft
- **WHEN** the user explicitly approves a specific draft
- **THEN** the system sends the approved text through the corresponding Business connection and records Telegram's result

#### Scenario: Draft is not approved or is rejected
- **WHEN** a draft is pending or rejected
- **THEN** the system does not send it

### Requirement: Local setup and data protection
The system SHALL provide a clone-and-run setup path, keep bot credentials and message data local, and exclude private runtime data from version control.

#### Scenario: User configures the tool
- **WHEN** the user follows the setup instructions
- **THEN** they can configure the bot token locally, connect the bot through Telegram Business settings, and run the collector without creating a Telegram client app

#### Scenario: Donation option is present
- **WHEN** donation information is shown
- **THEN** it is optional and does not gate collection, reports, or reply drafts

### Requirement: Run status and recovery
The system SHALL expose collector and processing status, preserve unprocessed updates after failures, and identify chats with incomplete processing.

#### Scenario: Processing fails after collection
- **WHEN** report generation or saving fails for a batch
- **THEN** the collected updates remain available for retry and the run is marked incomplete

#### Scenario: Local host or Codex is unavailable
- **WHEN** the local collector or Codex scheduled task is unavailable
- **THEN** the system reports that condition and does not claim successful processing
