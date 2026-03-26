#!/usr/bin/env python3
"""handoff: Session continuity summary for Foxtrich entities.

Prints a concise summary of recent activity to help a new session pick up
where the last one left off. Covers session logs, recently modified wiki
nodes, reading queue position, heartbeat status, and pending items.

Usage:
    handoff.py           # Full handoff summary
    handoff.py --brief   # Shorter version

Environment:
    FOXTRICH_HOME   Base directory (default: ~/.foxtrich)
"""

import os
import sys
import re
from datetime import datetime, timedelta
from pathlib import Path

# --- Configuration ---

def get_home() -> Path:
    return Path(os.environ.get("FOXTRICH_HOME", os.path.expanduser("~/.foxtrich")))

HOME = get_home()
WIKI_DIR = HOME / "wiki"
SESSIONS_DIR = HOME / "sessions"
HEARTBEAT_LOG = HOME / "heartbeat" / "heartbeat.log"
PENDING_DIR = WIKI_DIR / ".pending"
READING_QUEUE = HOME / "reading-queue.json"


# --- Session Logs ---

def get_recent_sessions(count: int = 5) -> list[dict]:
    """Get the N most recent session logs."""
    if not SESSIONS_DIR.exists():
        return []

    logs = []
    for f in SESSIONS_DIR.glob("conversation_*.log"):
        try:
            mtime = datetime.fromtimestamp(f.stat().st_mtime)
            size_kb = f.stat().st_size // 1024
            # Parse timestamp from filename
            match = re.search(r"conversation_(\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2})", f.name)
            start_time = None
            if match:
                try:
                    start_time = datetime.strptime(match.group(1), "%Y-%m-%d_%H-%M-%S")
                except ValueError:
                    pass
            logs.append({
                "path": f,
                "name": f.name,
                "size_kb": size_kb,
                "mtime": mtime,
                "start_time": start_time,
            })
        except OSError:
            continue

    logs.sort(key=lambda x: x["mtime"], reverse=True)
    return logs[:count]


# --- Wiki Activity ---

def get_recently_modified_wiki(hours: int = 48, count: int = 10) -> list[dict]:
    """Get wiki nodes modified in the last N hours."""
    if not WIKI_DIR.exists():
        return []

    cutoff = datetime.now() - timedelta(hours=hours)
    modified = []

    for dirpath, dirnames, filenames in os.walk(WIKI_DIR):
        # Skip .pending and .git
        dirnames[:] = [d for d in dirnames if d not in {".git", "__pycache__", ".pending"}]
        for f in filenames:
            if not f.endswith(".md"):
                continue
            if f == "METADATA.md":
                continue
            filepath = Path(dirpath) / f
            try:
                mtime = datetime.fromtimestamp(filepath.stat().st_mtime)
                if mtime > cutoff:
                    rel = str(filepath.relative_to(WIKI_DIR))
                    modified.append({"file": rel, "mtime": mtime})
            except OSError:
                continue

    modified.sort(key=lambda x: x["mtime"], reverse=True)
    return modified[:count]


# --- Reading Queue ---

def get_reading_queue_status() -> str:
    """Check the reading queue for current position."""
    import json

    # Check JSON reading queue (used by heartbeat.py)
    if READING_QUEUE.exists():
        try:
            with open(READING_QUEUE) as f:
                data = json.load(f)
            if isinstance(data, list):
                return f"Queue: {len(data)} texts"
            queue = data.get("queue", [])
            return f"Queue: {len(queue)} texts"
        except Exception:
            pass

    # Check heartbeat state for reading position
    state_file = HOME / "heartbeat" / "state.json"
    if state_file.exists():
        try:
            with open(state_file) as f:
                state = json.load(f)
            pos = state.get("reading_position", {})
            completed = state.get("readings_completed", [])
            current = pos.get("file")
            if current:
                return f"Reading: {current} (line {pos.get('line', 0)}), {len(completed)} completed"
            elif completed:
                return f"{len(completed)} texts completed, none in progress"
        except Exception:
            pass

    # Fallback: check reading-notes INDEX
    alt = WIKI_DIR / "reading-notes" / "INDEX.md"
    if alt.exists():
        try:
            content = alt.read_text()
            for line in content.splitlines():
                low = line.lower()
                if "current" in low or "now reading" in low or "next" in low:
                    return line.strip().lstrip("- ")
        except Exception:
            pass

    return "No reading queue found."


# --- Heartbeat ---

def get_heartbeat_status() -> dict:
    """Check heartbeat log for last run and mode."""
    status = {"last_run": None, "mode": "unknown", "summary": "No heartbeat log found."}

    if not HEARTBEAT_LOG.exists():
        return status

    try:
        content = HEARTBEAT_LOG.read_text()
        lines = content.strip().splitlines()
        if not lines:
            return status

        # Parse last few lines for timestamp and mode
        for line in reversed(lines[-20:]):
            if not status["last_run"]:
                match = re.search(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2})", line)
                if match:
                    try:
                        status["last_run"] = datetime.strptime(
                            match.group(1).replace("T", " "), "%Y-%m-%d %H:%M")
                    except ValueError:
                        pass
            low = line.lower()
            if status["mode"] == "unknown":
                if "autonomous" in low:
                    status["mode"] = "autonomous"
                elif "assisted" in low:
                    status["mode"] = "assisted"
                elif "session-only" in low:
                    status["mode"] = "session-only"

        if status["last_run"]:
            delta = datetime.now() - status["last_run"]
            hours = delta.total_seconds() / 3600
            status["summary"] = f"Last run: {status['last_run'].strftime('%Y-%m-%d %H:%M')} ({hours:.1f}h ago), mode: {status['mode']}"
        else:
            status["summary"] = f"Heartbeat log exists ({len(lines)} lines) but no timestamp parsed."

    except Exception as e:
        status["summary"] = f"Error reading heartbeat log: {e}"

    return status


# --- Pending Items ---

def get_pending_items() -> list[str]:
    """Check .pending directory for unmerged proposals."""
    if not PENDING_DIR.exists():
        return []
    items = []
    for f in PENDING_DIR.iterdir():
        if f.is_file() and f.suffix == ".md":
            items.append(f.name)
    return sorted(items)


# --- Output ---

def print_handoff(brief: bool = False):
    """Print the full handoff summary."""
    print()
    print("=" * 60)
    print("  Session Handoff Summary")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    # Recent sessions
    sessions = get_recent_sessions(3 if brief else 5)
    print(f"\n--- Recent Sessions ({len(sessions)}) ---")
    if sessions:
        for s in sessions:
            ts = s["start_time"].strftime("%Y-%m-%d %H:%M") if s["start_time"] else "?"
            print(f"  {ts}  {s['size_kb']}KB  {s['name']}")
    else:
        print("  No session logs found.")

    # Recently modified wiki nodes
    modified = get_recently_modified_wiki(hours=48 if not brief else 24)
    print(f"\n--- Recently Modified Wiki Nodes ({len(modified)}) ---")
    if modified:
        for m in modified:
            ts = m["mtime"].strftime("%m-%d %H:%M")
            print(f"  {ts}  {m['file']}")
    else:
        print("  No recent wiki changes.")

    # Reading queue
    print(f"\n--- Reading Queue ---")
    print(f"  {get_reading_queue_status()}")

    # Heartbeat
    hb = get_heartbeat_status()
    print(f"\n--- Heartbeat ---")
    print(f"  {hb['summary']}")

    # Pending items
    pending = get_pending_items()
    print(f"\n--- Pending Items ({len(pending)}) ---")
    if pending:
        for p in pending:
            print(f"  {p}")
    else:
        print("  No pending items.")

    print()
    print("=" * 60)
    print()


def main():
    brief = "--brief" in sys.argv
    print_handoff(brief=brief)


if __name__ == "__main__":
    main()
