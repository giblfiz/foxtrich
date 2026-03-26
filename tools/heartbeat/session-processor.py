#!/usr/bin/env python3
"""
Foxtrich Session Processor — Helper for heartbeat session-only mode.

Scans a sessions directory for .log files, checks which have been processed,
cleans ANSI codes, and invokes `claude -p` for each unprocessed session.

Can be used standalone or called by heartbeat.py.

Usage:
  session-processor.py                     # Process all unprocessed sessions
  session-processor.py --list              # List unprocessed sessions (no processing)
  session-processor.py --file SESSION.log  # Process a single file
  session-processor.py --reprocess         # Reprocess all sessions (ignore state)
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


# ============================================================================
# Configuration
# ============================================================================

FOXTRICH_HOME = Path(os.environ.get("FOXTRICH_HOME", Path.home() / ".foxtrich"))
STATE_FILE = FOXTRICH_HOME / "heartbeat" / "state.json"
SESSIONS_DIR = FOXTRICH_HOME / "sessions"
WIKI_DIR = FOXTRICH_HOME / "wiki"


# ============================================================================
# State
# ============================================================================

def load_state() -> Dict:
    """Load heartbeat state."""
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
        "stats": {},
    }


def save_state(state: Dict) -> None:
    """Save heartbeat state."""
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)
    except IOError as e:
        print(f"WARNING: Could not save state: {e}", file=sys.stderr)


# ============================================================================
# ANSI Stripping
# ============================================================================

def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes and common terminal control sequences."""
    # Standard ANSI escape sequences
    text = re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text)
    # OSC sequences (title setting, etc.)
    text = re.sub(r'\x1b\][^\x07]*\x07', '', text)
    # Other escape sequences
    text = re.sub(r'\x1b[^[](.)|\x1b\(B', '', text)
    # Carriage returns used for overwriting
    text = re.sub(r'\r(?!\n)', '', text)
    return text


# ============================================================================
# Session Discovery
# ============================================================================

def find_sessions(include_processed: bool = False) -> List[Path]:
    """Find session log files, optionally including already-processed ones."""
    if not SESSIONS_DIR.exists():
        return []

    state = load_state()
    processed = set(state.get("sessions_processed", []))

    sessions = []
    for log_file in sorted(SESSIONS_DIR.glob("*.log")):
        if include_processed or log_file.name not in processed:
            sessions.append(log_file)

    return sessions


# ============================================================================
# Processing
# ============================================================================

def build_prompt(session_path: Path, content: str) -> str:
    """Build the claude prompt for processing a session."""
    return f"""Scan this session log. Identify:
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


def process_one(session_path: Path, state: Dict) -> bool:
    """Process a single session log file.

    Returns True if successfully processed.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print(f"ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        return False

    # Read and clean
    try:
        with open(session_path, errors="replace") as f:
            raw = f.read()
    except IOError as e:
        print(f"ERROR: Could not read {session_path}: {e}", file=sys.stderr)
        return False

    content = strip_ansi(raw)

    # Truncate very long sessions
    max_chars = 50000
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n[... truncated at 50K chars ...]"

    if not content.strip():
        print(f"SKIP: {session_path.name} is empty after cleaning")
        return True  # Mark as processed — nothing to do

    prompt = build_prompt(session_path, content)
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] Processing: {session_path.name} ({len(content)} chars)")

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, "ANTHROPIC_API_KEY": api_key},
        )
        if result.returncode == 0:
            print(f"[{ts}] OK: {session_path.name}")
            if result.stdout.strip():
                # Print first few lines of output
                for line in result.stdout.strip().split("\n")[:3]:
                    print(f"  {line[:120]}")
            return True
        else:
            print(f"[{ts}] ERROR: {session_path.name} (exit {result.returncode})", file=sys.stderr)
            if result.stderr:
                print(f"  {result.stderr[:200]}", file=sys.stderr)
            return False
    except subprocess.TimeoutExpired:
        print(f"[{ts}] TIMEOUT: {session_path.name}", file=sys.stderr)
        return False
    except FileNotFoundError:
        print("ERROR: 'claude' command not found. Is Claude CLI installed?", file=sys.stderr)
        return False


# ============================================================================
# CLI
# ============================================================================

def main() -> int:
    args = sys.argv[1:]

    if "--help" in args or "-h" in args:
        print(__doc__)
        return 0

    if "--list" in args:
        sessions = find_sessions(include_processed="--all" in args)
        state = load_state()
        processed = set(state.get("sessions_processed", []))

        if not sessions:
            print("No session logs found.")
            return 0

        print(f"Sessions in {SESSIONS_DIR}/:\n")
        for s in sessions:
            marker = "[x]" if s.name in processed else "[ ]"
            size = s.stat().st_size
            print(f"  {marker} {s.name} ({size:,} bytes)")

        unprocessed = [s for s in sessions if s.name not in processed]
        print(f"\n{len(unprocessed)} unprocessed, {len(processed)} processed")
        return 0

    state = load_state()
    reprocess = "--reprocess" in args

    # Single file mode
    file_arg = None
    if "--file" in args:
        idx = args.index("--file")
        if idx + 1 < len(args):
            file_arg = args[idx + 1]

    if file_arg:
        path = SESSIONS_DIR / file_arg
        if not path.exists():
            path = Path(file_arg)  # Try as absolute path
        if not path.exists():
            print(f"ERROR: File not found: {file_arg}", file=sys.stderr)
            return 1
        success = process_one(path, state)
        if success:
            if path.name not in state.get("sessions_processed", []):
                state.setdefault("sessions_processed", []).append(path.name)
                save_state(state)
        return 0 if success else 1

    # Batch mode
    sessions = find_sessions(include_processed=reprocess)
    if reprocess:
        processed = set()
    else:
        processed = set(state.get("sessions_processed", []))
        sessions = [s for s in sessions if s.name not in processed]

    if not sessions:
        print("No unprocessed sessions found.")
        return 0

    print(f"Processing {len(sessions)} session(s)...\n")
    success_count = 0
    fail_count = 0

    for session_path in sessions:
        success = process_one(session_path, state)
        if success:
            success_count += 1
            if session_path.name not in state.get("sessions_processed", []):
                state.setdefault("sessions_processed", []).append(session_path.name)
                save_state(state)
        else:
            fail_count += 1

    print(f"\nDone: {success_count} processed, {fail_count} failed")
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
