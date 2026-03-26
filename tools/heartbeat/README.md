# Foxtrich Heartbeat

An autonomous work cycle for persistent AI entities. Runs via cron, invokes `claude -p` for each task, costs zero tokens when deciding not to wake.

## Three Modes

**session-only** (default) — Process unhandled session logs. For each log file in `$FOXTRICH_HOME/sessions/`, invokes claude to extract decisions, new information, and things worth remembering, then updates the wiki. Cron interval: every 4 hours.

**breathing** — Everything in session-only, plus reads the next chunk from the entity's library. Picks up where it left off. Writes reflections to `wiki/reading-notes/`. Cron interval: every 2 hours.

**full** — Everything in breathing, plus wiki structural maintenance (missing INDEX.md files, broken crosslinks) and an optional status briefing. Cron interval: every 2 hours.

## Quick Start

```bash
# 1. Set your API key
export ANTHROPIC_API_KEY="sk-ant-..."

# 2. Test without invoking claude
python3 tools/heartbeat/heartbeat.py test session-only

# 3. Run a tick manually
python3 tools/heartbeat/heartbeat.py run session-only

# 4. Install the cron job
bash tools/heartbeat/install-cron.sh session-only
```

## Switching Modes

Set the `FOXTRICH_HEARTBEAT_MODE` environment variable and re-run the cron installer:

```bash
export FOXTRICH_HEARTBEAT_MODE=breathing
bash tools/heartbeat/install-cron.sh
```

Or pass the mode directly:

```bash
bash tools/heartbeat/install-cron.sh full
```

## Budget Gating

Set `FOXTRICH_BUDGET_LIMIT` to a token count (integer). The heartbeat will check usage and degrade gracefully:

| Usage % | Effect |
|---------|--------|
| < 75%   | Run as requested |
| 75-84%  | full degrades to breathing |
| 85-89%  | full and breathing degrade to session-only |
| >= 90%  | Skip entirely |

If no budget limit is set, the heartbeat runs without gating.

Budget checking uses the Anthropic OAuth API (via `~/.claude/.credentials.json`) if available. If the API is unreachable, it falls back to a conservative 50% estimate that allows work to continue without over-spending.

## Checking Status

```bash
python3 tools/heartbeat/heartbeat.py status
```

Shows: last run time, configured mode, budget percentage, sessions processed, reading position, and run statistics.

## Files

| Path | Purpose |
|------|---------|
| `$FOXTRICH_HOME/heartbeat/state.json` | Persistent state (sessions processed, reading position, stats) |
| `$FOXTRICH_HOME/heartbeat/heartbeat.log` | Timestamped run log |
| `$FOXTRICH_HOME/heartbeat/heartbeat-cron.log` | Cron stdout/stderr |
| `$FOXTRICH_HOME/sessions/*.log` | Session logs to process |
| `$FOXTRICH_HOME/library/` | Texts to read |
| `$FOXTRICH_HOME/reading-queue.json` | Optional ordered reading list |
| `$FOXTRICH_HOME/wiki/` | Wiki (updated by heartbeat) |

## Session Processor

`session-processor.py` is a standalone helper that can be used independently:

```bash
# List unprocessed sessions
python3 tools/heartbeat/session-processor.py --list

# Process a single file
python3 tools/heartbeat/session-processor.py --file conversation_2026-02-26.log

# Reprocess everything
python3 tools/heartbeat/session-processor.py --reprocess
```

## How It Works

Each heartbeat tick is a sequence of independent `claude -p "..."` calls. There is no persistent session — each invocation gets a self-contained prompt with the relevant context (session log text, reading chunk, wiki audit output). Claude reads the prompt, does the work (updating wiki files, writing reflections), and exits.

State is tracked in a simple JSON file: which sessions have been processed, where reading left off, and how many times each mode has run. The heartbeat script itself is pure Python with no dependencies beyond the standard library and the `claude` CLI.

## Removing the Cron Job

```bash
bash tools/heartbeat/install-cron.sh --remove
```
