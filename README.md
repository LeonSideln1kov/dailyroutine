# Telegram routine for AI agents

Use this project when you want an AI agent to turn Telegram conversations into useful daily reports. Run the commands from an agent with local shell and file access, so the agent can collect messages, read local bundles, and save reports in the project. The collector keeps data on your Mac and sends only the chats that you place in `routineconfig.yaml` to the report workflow. This local filtering saves tokens because the agent does not reread unrelated chats or fetch the same messages from Telegram.

This project collects Telegram cloud chats that your account can access. It supports private chats, groups, supergroups, channels, and forum topics. Any AI agent that can run the local commands can create reports and reply drafts. The project does not use a Telegram bot, a model API, or a local model.

# Support me
 - USDT TRC20: TQoyibvcQ8QnfyQBxCJXbkTZzS77PxSBZG
 - USDT ERC20: 0xec948D055dAE47D0025bb78a807eD19C6dbDa3B0
 - USDT TON: UQC6S__tdQHiRxlrxo3J9FcfTaL7ZUL-3_CBxDbTW2_J1HWX

## First use

Complete these steps on the Mac that will run the collector.

### 1. Clone the project

```sh
git clone <repository-url>
cd daily_routine
```

Open the project folder in your AI coding agent.

### 2. Add Telegram credentials

If `.env` does not exist, copy the example file:

```sh
cp .env.example .env
```

Put your Telegram API values in `.env`:

```env
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
```

Keep `.env` private. Do not commit it or paste its contents into chat.

### 3. Create the project configuration

If `config.yaml` does not exist, copy the example file:

```sh
cp config.example.yaml config.yaml
```

The default timezone is `Europe/Moscow`. The initial history window is seven days. Set `telegram.history_days` to `0` to skip the initial history sync.

### 4. Install the project

```sh
python3 -m pip install -e .
```

### 5. Authorize your Telegram account

Run this command in a local terminal:

```sh
routine login
```

Enter your phone number, login code, and two-step password in that terminal. The project stores the reusable session in `.data/telegram-account.session`.

### 6. List available chats

```sh
routine chats
```

The command lists chat IDs, names, chat types, and forum topics. The account session cannot collect Secret Chats. Telegram ties Secret Chats to the device that created or accepted them.

### 7. Select chats for processing

Copy the example allow-list:

```sh
cp routineconfig.example.yaml routineconfig.yaml
```

Open `routineconfig.yaml` and replace the example ID with IDs from `routine chats`:

```yaml
Routines:
  - <routine_name>:
      - chats:
          - <telegram_chat_id>
          - <telegram_chat_id>
```

The collector can store messages from all accessible cloud chats. The AI agent processes only IDs in `routineconfig.yaml`.

### 8. Start the collector

```sh
routine collect
```

Keep this command running. It syncs the configured history window and stores new, edited, and deleted messages. It also stores forum topic IDs and names.

Open a second terminal for the remaining commands. Check the collector with:

```sh
routine status
```

### 9. Export messages for your AI agent

Export messages from every configured routine:

```sh
routine pending
```

Export messages from one routine:

```sh
routine pending --routine phd
```

The command prints the path to a local JSON bundle. Open the project in your AI agent and ask it to read that bundle and [TELEGRAM_ROUTINE.md](TELEGRAM_ROUTINE.md). The agent must create an output JSON under `.data/agent-output/`.

### 10. Import the report

After the agent saves the output JSON, run:

```sh
routine import-output \
  .data/bundles/pending-example.json \
  .data/agent-output/report.json
```

This command saves the Markdown and JSON reports. It marks the bundled messages as processed.

### 11. Review and send drafts

List drafts:

```sh
routine drafts
```

Edit a draft when needed:

```sh
routine draft edit <draft-id> --text 'Updated message text'
```

Approve one draft:

```sh
routine draft approve <draft-id>
```

Send the approved draft:

```sh
routine send <draft-id>
```

The project never sends a pending or rejected draft. If the collector runs, the send command places the approved draft in its local send queue.

## Use with different AI agents

The repository does not depend on one AI vendor. Use any agent that can open the project, run shell commands, read files, and write files.

For Codex, open the repository in code mode. For Claude Code, run `claude` from the repository directory. For OpenCode, run `opencode` from the repository directory. Then tell the agent to read `TELEGRAM_ROUTINE.md`, run `routine pending --routine <name>`, create the required output JSON, and run `routine import-output`.

The command contract is the same for every agent. The Telegram collector creates local JSON input, and the agent creates local Markdown and JSON output. The agent does not need a Telegram plugin or a separate model API key.

## Daily operation

Keep `routine collect` running on weekdays. The intended report times are 08:00 and 14:00 in the `Europe/Moscow` timezone. Saturday and Sunday are skipped. Your AI agent must have scheduled tasks that run the workflow in [TELEGRAM_ROUTINE.md](TELEGRAM_ROUTINE.md).

At each report time, the agent runs `routine pending`, reads the bundle, writes the report and drafts, and runs `routine import-output`. A report highlights decisions, commitments, deadlines, risks, blockers, requests, and action items. It links each item to its source message.

## Data and limits

The project stores credentials, the Telegram session, messages, reports, and state on the local Mac. Git ignores these files. If the session file is exposed, revoke it from Telegram device settings.

The project processes cloud chats that the account can access. It does not collect Secret Chats. It does not find recruiters or send CVs or cover letters. Review Telegram's [API terms](https://core.telegram.org/api/terms) before you use collected content with AI tools.
