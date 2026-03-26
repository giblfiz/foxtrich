#!/usr/bin/env python3
"""
Foxtrich Saccade — Rapid Environmental Scanner

Named for the eye's rapid involuntary scanning movements. Runs every 3-5
minutes via cron. Pure deterministic checks — zero LLM tokens when nothing
needs attention. When it finds uncooked session logs, it fires off processing
immediately.

Three temporal scales of awareness:
  Saccade (notice, 3 min) → Heartbeat (reflect, 2 hr) → Session (engage, on-demand)

The saccade is dumb by design. It doesn't understand, doesn't reflect. It
just notices. If it needs to be smart, that's a heartbeat job.

Usage:
  saccade.py              # Run one tick (cron default)
  saccade.py status       # Show state and pending work
  saccade.py --dry-run    # Check without acting
  saccade.py --help       # Show help
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


# ============================================================================
# Configuration
# ============================================================================

FOXTRICH_HOME = Path(os.environ.get("FOXTRICH_HOME", Path.home() / ".foxtrich"))
SACCADE_DIR = FOXTRICH_HOME / "saccade"
STATE_FILE = SACCADE_DIR / "state.json"
LOG_FILE = SACCADE_DIR / "saccade.log"

SESSIONS_DIR = FOXTRICH_HOME / "sessions"
HEARTBEAT_STATE = FOXTRICH_HOME / "heartbeat" / "state.json"
SESSION_PROCESSOR = FOXTRICH_HOME / "tools" / "heartbeat" / "session-processor.py"
WIKI_PENDING = FOXTRICH_HOME / "wiki" / ".pending"
AIR_LOG_GLOB = "/tmp/foxtrich-air-log-*.md"


# ============================================================================
# Logging
# ============================================================================

def log(message: str) -> None:
    """Append one-line timestamped entry to saccade log."""
    SACCADE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {message}"
    try:
        # Auto-rotate at 5K lines
        if LOG_FILE.exists():
            line_count = sum(1 for _ in open(LOG_FILE))
            if line_count > 5000:
                lines = LOG_FILE.read_text().splitlines()
                LOG_FILE.write_text("\n".join(lines[-2500:]) + "\n")
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except IOError:
        pass


# ============================================================================
# State
# ============================================================================

def load_state() -> Dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except (json.JSONDecodeError, IOError):
            pass
    return {
        "last_tick": None,
        "sessions_processed": [],
        "ticks": 0,
        "actions": 0,
    }


def save_state(state: Dict) -> None:
    SACCADE_DIR.mkdir(parents=True, exist_ok=True)
    state["last_tick"] = datetime.now(timezone.utc).isoformat()
    state["ticks"] = state.get("ticks", 0) + 1
    STATE_FILE.write_text(json.dumps(state, indent=2))


# ============================================================================
# Signals
# ============================================================================

def find_uncooked_sessions(state: Dict) -> List[Path]:
    """Find session logs not yet processed."""
    if not SESSIONS_DIR.exists():
        return []

    # Merge knowledge from both saccade state and heartbeat state
    processed = set(state.get("sessions_processed", []))

    # Also check heartbeat state so we don't double-process
    if HEARTBEAT_STATE.exists():
        try:
            hb = json.loads(HEARTBEAT_STATE.read_text())
            processed.update(hb.get("sessions_processed", []))
        except (json.JSONDecodeError, IOError):
            pass

    uncooked = []
    for log_file in sorted(SESSIONS_DIR.glob("*.log")):
        if log_file.name not in processed:
            # Only process logs older than 30 seconds (session might still be active)
            try:
                age = datetime.now().timestamp() - log_file.stat().st_mtime
                if age > 30:
                    uncooked.append(log_file)
            except OSError:
                pass

    return uncooked


def find_pending_wiki() -> List[Path]:
    """Check for pending wiki proposals."""
    if not WIKI_PENDING.exists():
        return []
    return list(WIKI_PENDING.glob("*.md"))


def find_air_logs() -> List[Path]:
    """Check for unprocessed air logs in /tmp/."""
    from glob import glob
    return [Path(p) for p in glob(AIR_LOG_GLOB)]


# ============================================================================
# Actions
# ============================================================================

def process_sessions(sessions: List[Path], state: Dict, dry_run: bool = False) -> int:
    """Fire off session processing for uncooked logs.

    Returns count of sessions dispatched.
    """
    if not sessions:
        return 0

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log("SKIP sessions: no ANTHROPIC_API_KEY")
        return 0

    if not SESSION_PROCESSOR.exists():
        log(f"SKIP sessions: processor not found at {SESSION_PROCESSOR}")
        return 0

    dispatched = 0
    for session_path in sessions:
        if dry_run:
            log(f"DRY-RUN: would process {session_path.name}")
            dispatched += 1
            continue

        log(f"Processing: {session_path.name}")
        try:
            # Run session processor directly (not background — saccade is already a cron job)
            result = subprocess.run(
                [sys.executable, str(SESSION_PROCESSOR), "--file", session_path.name],
                capture_output=True,
                text=True,
                timeout=180,
                env={**os.environ, "FOXTRICH_HOME": str(FOXTRICH_HOME)},
            )
            if result.returncode == 0:
                log(f"OK: {session_path.name}")
                state.setdefault("sessions_processed", []).append(session_path.name)
                dispatched += 1
            else:
                log(f"FAIL: {session_path.name} (exit {result.returncode})")
                if result.stderr:
                    log(f"  stderr: {result.stderr[:200]}")
        except subprocess.TimeoutExpired:
            log(f"TIMEOUT: {session_path.name}")
        except Exception as e:
            log(f"ERROR: {session_path.name}: {e}")

    return dispatched


# ============================================================================
# Main tick
# ============================================================================

def tick(dry_run: bool = False) -> None:
    """Run one saccade tick."""
    state = load_state()

    # --- Check signals (zero LLM cost) ---
    uncooked = find_uncooked_sessions(state)
    pending_wiki = find_pending_wiki()
    air_logs = find_air_logs()

    signals = []
    if uncooked:
        signals.append(f"{len(uncooked)} uncooked session(s)")
    if pending_wiki:
        signals.append(f"{len(pending_wiki)} pending wiki proposal(s)")
    if air_logs:
        signals.append(f"{len(air_logs)} air log(s)")

    if not signals:
        # Nothing to do — silent tick
        save_state(state)
        return

    log(f"Signals: {', '.join(signals)}")

    # --- Act on signals ---
    actions = 0

    # Session logs are highest priority — process immediately
    if uncooked:
        actions += process_sessions(uncooked, state, dry_run=dry_run)

    # Pending wiki and air logs are noted but left for heartbeat
    # (they need reflection, not just processing)
    if pending_wiki and not dry_run:
        log(f"Noted: {len(pending_wiki)} wiki proposals awaiting heartbeat review")
    if air_logs and not dry_run:
        log(f"Noted: {len(air_logs)} air logs awaiting heartbeat/den processing")

    state["actions"] = state.get("actions", 0) + actions
    save_state(state)

    if actions:
        log(f"Tick complete: {actions} action(s)")


# ============================================================================
# CLI
# ============================================================================

def cmd_status() -> None:
    """Show saccade status."""
    state = load_state()
    uncooked = find_uncooked_sessions(state)
    pending = find_pending_wiki()
    air_logs = find_air_logs()

    print(f"\n=== FOXTRICH SACCADE STATUS ===")
    print(f"Last tick: {state.get('last_tick', 'never')}")
    print(f"Total ticks: {state.get('ticks', 0)}")
    print(f"Total actions: {state.get('actions', 0)}")
    print(f"Sessions cooked: {len(state.get('sessions_processed', []))}")
    print(f"\nPending signals:")
    print(f"  Uncooked sessions: {len(uncooked)}")
    for s in uncooked[:5]:
        print(f"    - {s.name}")
    print(f"  Wiki proposals: {len(pending)}")
    print(f"  Air logs: {len(air_logs)}")
    print()


def main() -> int:
    args = sys.argv[1:]

    if "--help" in args or "-h" in args:
        print(__doc__)
        return 0

    if "status" in args:
        cmd_status()
        return 0

    dry_run = "--dry-run" in args

    tick(dry_run=dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
