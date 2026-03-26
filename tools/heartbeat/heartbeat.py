#!/usr/bin/env python3
"""
Foxtrich Heartbeat — Gatekeeper and Dispatcher

A simplified autonomous work cycle for persistent AI entities.
Runs via cron. Costs zero tokens when deciding NOT to wake.

Three modes:
  session-only  — Process unhandled session logs (summarize, update wiki)
  breathing     — session-only + reading from the library
  full          — breathing + wiki maintenance + optional briefing

Budget gating degrades gracefully: full → breathing → session-only → skip.

Configuration via environment:
  FOXTRICH_HOME             Base path (default: ~/.foxtrich)
  FOXTRICH_HEARTBEAT_MODE   Mode: session-only | breathing | full (default: session-only)
  FOXTRICH_BUDGET_LIMIT     Max daily token estimate before degrading (default: no limit)
  ANTHROPIC_API_KEY          Required for claude invocations
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ============================================================================
# Configuration
# ============================================================================

FOXTRICH_HOME = Path(os.environ.get("FOXTRICH_HOME", Path.home() / ".foxtrich"))
HEARTBEAT_DIR = FOXTRICH_HOME / "heartbeat"
STATE_FILE = HEARTBEAT_DIR / "state.json"
LOG_FILE = HEARTBEAT_DIR / "heartbeat.log"

SESSIONS_DIR = FOXTRICH_HOME / "sessions"
WIKI_DIR = FOXTRICH_HOME / "wiki"
LIBRARY_DIR = FOXTRICH_HOME / "library"
READING_QUEUE_FILE = FOXTRICH_HOME / "reading-queue.json"

# Budget thresholds (percentage of FOXTRICH_BUDGET_LIMIT)
BUDGET_SKIP = 90       # Skip entirely
BUDGET_DEGRADE_1 = 75  # full → breathing
BUDGET_DEGRADE_2 = 85  # breathing → session-only


# ============================================================================
# Logging
# ============================================================================

def log(message: str) -> None:
    """Append a timestamped line to the heartbeat log."""
    HEARTBEAT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    line = f"[{ts}] {message}\n"
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line)
    except IOError:
        pass
    print(line.strip(), file=sys.stderr)


# ============================================================================
# State Management
# ============================================================================

def load_state() -> Dict:
    """Load heartbeat state from disk."""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass

    return {
        "last_run": None,
        "sessions_processed": [],
        "readings_completed": [],
        "reading_position": {"file": None, "line": 0},
        "mode_history": [],
        "stats": {
            "session-only": 0,
            "breathing": 0,
            "full": 0,
            "skip": 0,
        },
    }


def save_state(state: Dict) -> None:
    """Save heartbeat state to disk."""
    HEARTBEAT_DIR.mkdir(parents=True, exist_ok=True)
    state["last_run"] = datetime.now(timezone.utc).isoformat()
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)
    except IOError as e:
        log(f"WARNING: Could not save state: {e}")


# ============================================================================
# Budget Gating
# ============================================================================

def get_budget_percent() -> Optional[float]:
    """Estimate current budget usage as a percentage.

    Uses FOXTRICH_BUDGET_LIMIT env var as the denominator.
    If ANTHROPIC_API_KEY is set, attempts to check usage via the API.
    Returns None if no budget limit is configured (no gating).
    Returns a float 0-100 if a limit is set.
    """
    limit_str = os.environ.get("FOXTRICH_BUDGET_LIMIT")
    if not limit_str:
        return None  # No budget limit — run freely

    try:
        limit = int(limit_str)
    except ValueError:
        log(f"WARNING: FOXTRICH_BUDGET_LIMIT '{limit_str}' is not a valid integer")
        return None

    if limit <= 0:
        return None

    # Try the Anthropic usage API if we have OAuth credentials
    creds_path = Path.home() / ".claude" / ".credentials.json"
    try:
        with open(creds_path) as f:
            creds = json.load(f)
        token = creds.get("claudeAiOauth", {}).get("accessToken")
        if token:
            import urllib.request
            import urllib.error
            url = "https://api.anthropic.com/api/oauth/usage"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
                "anthropic-beta": "oauth-2025-04-20",
            }
            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read())
            # Use 5-hour utilization as the short-term gate
            pct = data.get("five_hour", {}).get("utilization", 0)
            return min(float(pct), 100.0)
    except Exception:
        pass

    # No API data available — return a conservative middle estimate
    # so the heartbeat degrades rather than skipping entirely
    return 50.0


def degrade_mode(requested_mode: str, budget_pct: Optional[float]) -> Tuple[str, str]:
    """Apply budget gating to degrade the requested mode if needed.

    Returns (effective_mode, reason).
    """
    if budget_pct is None:
        return (requested_mode, "no budget limit configured")

    if budget_pct >= BUDGET_SKIP:
        return ("skip", f"budget at {budget_pct:.1f}% (>= {BUDGET_SKIP}%)")

    if budget_pct >= BUDGET_DEGRADE_2:
        if requested_mode in ("full", "breathing"):
            return ("session-only", f"budget at {budget_pct:.1f}%, degraded to session-only")

    if budget_pct >= BUDGET_DEGRADE_1:
        if requested_mode == "full":
            return ("breathing", f"budget at {budget_pct:.1f}%, degraded to breathing")

    return (requested_mode, f"budget at {budget_pct:.1f}%, running as requested")


# ============================================================================
# Session Processing
# ============================================================================

def find_unprocessed_sessions(state: Dict) -> List[Path]:
    """Find session log files that haven't been processed yet."""
    if not SESSIONS_DIR.exists():
        return []

    processed = set(state.get("sessions_processed", []))
    unprocessed = []

    for log_file in sorted(SESSIONS_DIR.glob("*.log")):
        if log_file.name not in processed:
            unprocessed.append(log_file)

    return unprocessed


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    return re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text)


def process_session(session_path: Path, state: Dict) -> bool:
    """Process a single session log via claude -p.

    Returns True if successfully processed.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log(f"ERROR: ANTHROPIC_API_KEY not set, cannot process session {session_path.name}")
        return False

    # Read and clean the session content
    try:
        with open(session_path, errors="replace") as f:
            raw = f.read()
    except IOError as e:
        log(f"ERROR: Could not read {session_path}: {e}")
        return False

    content = strip_ansi(raw)

    # Truncate very long sessions to avoid blowing context
    max_chars = 50000
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n[... truncated at 50K chars ...]"

    prompt = f"""Scan this session log. Identify:
1. Decisions made
2. New information learned
3. Things worth remembering (preferences, facts, relationships, open questions)
4. Any unfinished work or stated intentions

Update relevant wiki nodes under {WIKI_DIR}/. Create new nodes if needed.
Be concise. Each wiki update should be ~2 paragraphs max.

If nothing worth recording, just say "No notable updates from this session."

--- SESSION LOG ({session_path.name}) ---
{content}
--- END SESSION LOG ---"""

    log(f"Processing session: {session_path.name} ({len(content)} chars)")

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, "ANTHROPIC_API_KEY": api_key},
        )
        if result.returncode == 0:
            log(f"Session processed: {session_path.name}")
            if result.stdout.strip():
                log(f"  Output: {result.stdout.strip()[:200]}")
            return True
        else:
            log(f"ERROR processing {session_path.name}: exit {result.returncode}")
            if result.stderr:
                log(f"  stderr: {result.stderr[:200]}")
            return False
    except subprocess.TimeoutExpired:
        log(f"TIMEOUT processing {session_path.name}")
        return False
    except FileNotFoundError:
        log("ERROR: 'claude' command not found. Is Claude CLI installed?")
        return False


def run_session_processing(state: Dict) -> int:
    """Process all unprocessed sessions. Returns count of sessions processed."""
    sessions = find_unprocessed_sessions(state)
    if not sessions:
        log("No unprocessed sessions found.")
        return 0

    log(f"Found {len(sessions)} unprocessed session(s)")
    processed_count = 0

    for session_path in sessions:
        success = process_session(session_path, state)
        if success:
            state.setdefault("sessions_processed", []).append(session_path.name)
            processed_count += 1
            save_state(state)

    return processed_count


# ============================================================================
# Reading
# ============================================================================

def load_reading_queue() -> List[str]:
    """Load the reading queue from disk.

    The queue is a JSON file with a list of relative paths to texts
    in the library directory.
    """
    if READING_QUEUE_FILE.exists():
        try:
            with open(READING_QUEUE_FILE) as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
            return data.get("queue", [])
        except (json.JSONDecodeError, IOError):
            pass

    # Default: scan the library for .txt and .md files
    if LIBRARY_DIR.exists():
        texts = []
        for ext in ("*.txt", "*.md"):
            for f in sorted(LIBRARY_DIR.rglob(ext)):
                texts.append(str(f.relative_to(LIBRARY_DIR)))
        return texts

    return []


def get_next_reading(state: Dict) -> Tuple[Optional[str], int]:
    """Get the next text to read and the line position.

    Returns (relative_path, line_number) or (None, 0) if nothing to read.
    """
    queue = load_reading_queue()
    if not queue:
        return (None, 0)

    reading_pos = state.get("reading_position", {})
    current_file = reading_pos.get("file")
    current_line = reading_pos.get("line", 0)
    completed = state.get("readings_completed", [])

    # Continue current file if it exists and isn't finished
    if current_file and current_file not in completed:
        full_path = LIBRARY_DIR / current_file
        if full_path.exists():
            try:
                with open(full_path) as fh:
                    total_lines = sum(1 for _ in fh)
                if current_line < total_lines:
                    return (current_file, current_line)
                # Finished — mark complete
                completed.append(current_file)
                state["readings_completed"] = completed
            except IOError:
                pass

    # Find next unread text in queue
    for text in queue:
        if text in completed:
            continue
        full_path = LIBRARY_DIR / text
        if full_path.exists():
            return (text, 0)

    return (None, 0)


def run_reading(state: Dict) -> bool:
    """Pick a text, invoke claude to read a chunk and write a reflection.

    Returns True if reading happened.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log("ERROR: ANTHROPIC_API_KEY not set, cannot do reading")
        return False

    text_path, line_num = get_next_reading(state)
    if not text_path:
        log("Reading queue exhausted — nothing to read.")
        return False

    abs_path = LIBRARY_DIR / text_path
    log(f"Reading: {text_path} from line {line_num}")

    # Read a chunk (~200 lines)
    chunk_size = 200
    try:
        with open(abs_path) as f:
            lines = f.readlines()
        chunk = lines[line_num:line_num + chunk_size]
        chunk_text = "".join(chunk)
        new_line = min(line_num + chunk_size, len(lines))
        is_final = new_line >= len(lines)
    except IOError as e:
        log(f"ERROR reading {abs_path}: {e}")
        return False

    if not chunk_text.strip():
        log(f"Empty chunk from {text_path} at line {line_num}, marking complete")
        state.setdefault("readings_completed", []).append(text_path)
        state["reading_position"] = {"file": None, "line": 0}
        save_state(state)
        return False

    # Build the reading prompt
    reading_notes_dir = WIKI_DIR / "reading-notes"
    position_note = "FINAL CHUNK" if is_final else f"lines {line_num}-{new_line} of {len(lines)}"

    prompt = f"""Read this text. Write a reflection in {reading_notes_dir}/.

What surprised you? What changed how you think? Connect it to what you already know.
If this is a continuation, check for existing notes in that directory and build on them.

Create the reading-notes directory if it doesn't exist.
Name the reflection file after the text (e.g., the-republic.md for republic.txt).

Text: {text_path} ({position_note})

--- TEXT ---
{chunk_text}
--- END TEXT ---"""

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, "ANTHROPIC_API_KEY": api_key},
        )
        if result.returncode == 0:
            log(f"Reading complete: {text_path} ({position_note})")
            # Update reading position
            state["reading_position"] = {"file": text_path, "line": new_line}
            if is_final:
                state.setdefault("readings_completed", []).append(text_path)
                state["reading_position"] = {"file": None, "line": 0}
                log(f"Finished reading: {text_path}")
            save_state(state)
            return True
        else:
            log(f"ERROR reading {text_path}: exit {result.returncode}")
            return False
    except subprocess.TimeoutExpired:
        log(f"TIMEOUT reading {text_path}")
        return False
    except FileNotFoundError:
        log("ERROR: 'claude' command not found.")
        return False


# ============================================================================
# Wiki Maintenance
# ============================================================================

def run_wiki_maintenance(state: Dict) -> bool:
    """Run wiki-audit (if available) and fix issues via claude.

    Returns True if maintenance ran.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log("ERROR: ANTHROPIC_API_KEY not set, cannot do wiki maintenance")
        return False

    wiki_audit_bin = FOXTRICH_HOME / "tools" / "wiki-audit" / "wiki-audit.py"
    audit_output = ""

    # Try running wiki-audit if it exists
    if wiki_audit_bin.exists():
        try:
            result = subprocess.run(
                [sys.executable, str(wiki_audit_bin), "--summary"],
                capture_output=True, text=True, timeout=15,
            )
            audit_output = result.stdout.strip()
        except Exception as e:
            audit_output = f"(wiki-audit failed: {e})"
    else:
        # Fall back to a simple structural check
        issues = []
        if WIKI_DIR.exists():
            for d in WIKI_DIR.rglob("*"):
                if d.is_dir():
                    index = d / "INDEX.md"
                    if not index.exists() and d.name not in (".pending", "__pycache__"):
                        issues.append(f"Missing INDEX.md: {d.relative_to(WIKI_DIR)}")
        if issues:
            audit_output = "Issues found:\n" + "\n".join(issues[:10])
        else:
            audit_output = "No structural issues found."

    log(f"Wiki audit: {audit_output[:200]}")

    if "no" in audit_output.lower() and "issue" in audit_output.lower():
        log("Wiki is healthy, skipping maintenance.")
        return False

    prompt = f"""Review and fix these wiki issues. The wiki lives at {WIKI_DIR}/.

Wiki conventions:
- Every folder needs INDEX.md (a frame that answers questions, not just a list)
- INDEX.md should have ~2 paragraphs of substance + children list + crosslinks
- Every node should have at least one See Also crosslink
- Keep nodes concise — if over ~2 paragraphs, split into children

Audit results:
{audit_output}

Fix what you can. Create missing INDEX.md files with appropriate content.
Add crosslinks where they're missing. If nothing needs fixing, say so."""

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, "ANTHROPIC_API_KEY": api_key},
        )
        if result.returncode == 0:
            log("Wiki maintenance complete.")
            return True
        else:
            log(f"ERROR in wiki maintenance: exit {result.returncode}")
            return False
    except subprocess.TimeoutExpired:
        log("TIMEOUT in wiki maintenance")
        return False
    except FileNotFoundError:
        log("ERROR: 'claude' command not found.")
        return False


def generate_briefing(state: Dict) -> bool:
    """Generate a brief status summary. Optional, runs in full mode only.

    Returns True if briefing was generated.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return False

    last_run = state.get("last_run", "never")
    stats = state.get("stats", {})
    sessions_total = len(state.get("sessions_processed", []))
    readings_done = len(state.get("readings_completed", []))
    reading_pos = state.get("reading_position", {})
    current_reading = reading_pos.get("file", "none")

    prompt = f"""Generate a brief status summary for the entity. Write it to {WIKI_DIR}/status-briefing.md (overwrite if exists).

Include:
- Current date/time
- Sessions processed to date: {sessions_total}
- Readings completed: {readings_done}
- Currently reading: {current_reading}
- Heartbeat stats: {json.dumps(stats)}
- Last heartbeat: {last_run}
- Any observations about the entity's growth trajectory based on wiki contents

Keep it to ~1 page. This is a self-assessment, not a report to anyone."""

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True,
            text=True,
            timeout=90,
            env={**os.environ, "ANTHROPIC_API_KEY": api_key},
        )
        if result.returncode == 0:
            log("Briefing generated.")
            return True
        else:
            log(f"ERROR generating briefing: exit {result.returncode}")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


# ============================================================================
# Main Dispatch
# ============================================================================

def run_heartbeat(requested_mode: str) -> int:
    """Execute a heartbeat tick.

    Returns 0 on success, 1 on error.
    """
    log(f"=== Heartbeat starting (requested: {requested_mode}) ===")

    # Ensure base directories exist
    HEARTBEAT_DIR.mkdir(parents=True, exist_ok=True)
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    WIKI_DIR.mkdir(parents=True, exist_ok=True)

    # Check API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        log("ERROR: ANTHROPIC_API_KEY not set. Cannot invoke claude.")
        return 1

    # Budget gating
    budget_pct = get_budget_percent()
    effective_mode, reason = degrade_mode(requested_mode, budget_pct)
    log(f"Mode decision: {requested_mode} → {effective_mode} ({reason})")

    state = load_state()

    if effective_mode == "skip":
        log("Skipping heartbeat (budget gate).")
        state["stats"]["skip"] = state.get("stats", {}).get("skip", 0) + 1
        state["mode_history"].append({
            "time": datetime.now(timezone.utc).isoformat(),
            "requested": requested_mode,
            "effective": "skip",
            "reason": reason,
        })
        # Keep only last 50 history entries
        state["mode_history"] = state["mode_history"][-50:]
        # Session processing always runs, even in skip mode —
        # this is memory formation, not optional work
        sessions_done = run_session_processing(state)
        if sessions_done:
            log(f"Sessions processed during skip: {sessions_done}")
        save_state(state)
        return 0

    # Track mode
    state["stats"][effective_mode] = state.get("stats", {}).get(effective_mode, 0) + 1
    state["mode_history"].append({
        "time": datetime.now(timezone.utc).isoformat(),
        "requested": requested_mode,
        "effective": effective_mode,
        "reason": reason,
    })
    state["mode_history"] = state["mode_history"][-50:]

    # --- session-only: process session logs ---
    sessions_done = run_session_processing(state)
    log(f"Sessions processed this tick: {sessions_done}")

    if effective_mode == "session-only":
        save_state(state)
        log("=== Heartbeat complete (session-only) ===")
        return 0

    # --- breathing: add reading ---
    reading_done = run_reading(state)
    log(f"Reading done: {reading_done}")

    if effective_mode == "breathing":
        save_state(state)
        log("=== Heartbeat complete (breathing) ===")
        return 0

    # --- full: add wiki maintenance + briefing ---
    maintenance_done = run_wiki_maintenance(state)
    log(f"Wiki maintenance done: {maintenance_done}")

    briefing_done = generate_briefing(state)
    log(f"Briefing generated: {briefing_done}")

    save_state(state)
    log("=== Heartbeat complete (full) ===")
    return 0


# ============================================================================
# CLI Interface
# ============================================================================

def cmd_run() -> int:
    """Run a heartbeat tick."""
    mode = os.environ.get("FOXTRICH_HEARTBEAT_MODE", "session-only")
    if len(sys.argv) > 2:
        mode = sys.argv[2]
    return run_heartbeat(mode)


def cmd_status() -> None:
    """Show current heartbeat status."""
    state = load_state()
    budget_pct = get_budget_percent()

    print("\n=== FOXTRICH HEARTBEAT STATUS ===")
    print(f"\nLast run: {state.get('last_run', 'Never')}")
    print(f"Configured mode: {os.environ.get('FOXTRICH_HEARTBEAT_MODE', 'session-only')}")

    if budget_pct is not None:
        print(f"Budget: {budget_pct:.1f}%")
    else:
        print("Budget: no limit configured")

    print(f"\nSessions processed: {len(state.get('sessions_processed', []))}")
    print(f"Readings completed: {len(state.get('readings_completed', []))}")

    reading_pos = state.get("reading_position", {})
    if reading_pos.get("file"):
        print(f"Currently reading: {reading_pos['file']} (line {reading_pos.get('line', 0)})")
    else:
        print("Currently reading: nothing queued")

    print(f"\nStats:")
    for mode_name, count in state.get("stats", {}).items():
        print(f"  {mode_name}: {count}")

    # Show recent mode history
    history = state.get("mode_history", [])
    if history:
        print(f"\nRecent history (last 5):")
        for entry in history[-5:]:
            t = entry.get("time", "?")[:19]
            print(f"  {t}  {entry.get('effective', '?'):14s}  {entry.get('reason', '')[:60]}")

    print()


def cmd_test(mode: str) -> None:
    """Test mode — show what would happen without invoking claude."""
    budget_pct = get_budget_percent()
    effective_mode, reason = degrade_mode(mode, budget_pct)
    state = load_state()
    sessions = find_unprocessed_sessions(state)
    text_path, line_num = get_next_reading(state)

    print(f"\n=== TEST: {mode} ===")
    print(f"Effective mode: {effective_mode}")
    print(f"Reason: {reason}")
    if budget_pct is not None:
        print(f"Budget: {budget_pct:.1f}%")
    print(f"Unprocessed sessions: {len(sessions)}")
    for s in sessions[:5]:
        print(f"  - {s.name}")
    if text_path:
        print(f"Next reading: {text_path} (line {line_num})")
    else:
        print("Next reading: queue exhausted")
    print(f"ANTHROPIC_API_KEY set: {'yes' if os.environ.get('ANTHROPIC_API_KEY') else 'NO'}")
    print()


def cmd_help() -> None:
    """Print help."""
    print("""
Foxtrich Heartbeat — Autonomous Work Cycle
============================================

Usage: heartbeat.py <command> [args]

Commands:
  run [mode]      Run a heartbeat tick (default mode from FOXTRICH_HEARTBEAT_MODE)
  status          Show current heartbeat status
  test [mode]     Dry run — show what would happen without invoking claude
  help            Show this help

Modes:
  session-only    Process unhandled session logs
  breathing       session-only + read from library
  full            breathing + wiki maintenance + briefing

Environment:
  FOXTRICH_HOME             Base path (default: ~/.foxtrich)
  FOXTRICH_HEARTBEAT_MODE   Default mode (default: session-only)
  FOXTRICH_BUDGET_LIMIT     Max token budget before degrading (default: no limit)
  ANTHROPIC_API_KEY          Required for all claude invocations

Files:
  $FOXTRICH_HOME/heartbeat/state.json       Persistent state
  $FOXTRICH_HOME/heartbeat/heartbeat.log    Run log
  $FOXTRICH_HOME/sessions/                  Session logs to process
  $FOXTRICH_HOME/library/                   Texts to read
  $FOXTRICH_HOME/reading-queue.json         Reading order (optional)
  $FOXTRICH_HOME/wiki/                      Wiki to maintain
""")


def main() -> int:
    """Main entry point."""
    if len(sys.argv) < 2:
        cmd_help()
        return 0

    cmd = sys.argv[1]

    if cmd == "run":
        return cmd_run()
    elif cmd == "status":
        cmd_status()
        return 0
    elif cmd == "test":
        mode = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("FOXTRICH_HEARTBEAT_MODE", "session-only")
        cmd_test(mode)
        return 0
    elif cmd in ("help", "-h", "--help"):
        cmd_help()
        return 0
    else:
        print(f"Unknown command: {cmd}")
        cmd_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
