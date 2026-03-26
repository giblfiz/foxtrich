#!/usr/bin/env python3
"""health: Simple health checker for Foxtrich entities.

Checks wiki presence, heartbeat status, session processing, reading queue,
and wiki-audit issues. Prints a status dashboard to stdout.

Usage:
    health.py          # Full dashboard
    health.py --brief  # One-line status

Environment:
    FOXTRICH_HOME   Base directory (default: ~/.foxtrich)
"""

import os
import sys
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

# --- Configuration ---

def get_home() -> Path:
    return Path(os.environ.get("FOXTRICH_HOME", os.path.expanduser("~/.foxtrich")))

HOME = get_home()
WIKI_DIR = HOME / "wiki"
SESSIONS_DIR = HOME / "sessions"
HEARTBEAT_LOG = HOME / "heartbeat" / "heartbeat.log"


# --- Checks ---

def check_wiki() -> dict:
    """Is the wiki directory present and non-empty?"""
    if not WIKI_DIR.exists():
        return {"ok": False, "detail": "Wiki directory not found"}

    md_count = 0
    dir_count = 0
    for dirpath, dirnames, filenames in os.walk(WIKI_DIR):
        dirnames[:] = [d for d in dirnames if d not in {".git", "__pycache__", ".pending"}]
        dir_count += len(dirnames)
        md_count += sum(1 for f in filenames if f.endswith(".md"))

    if md_count == 0:
        return {"ok": False, "detail": "Wiki exists but contains no .md files"}

    has_index = (WIKI_DIR / "INDEX.md").exists()
    return {
        "ok": True,
        "detail": f"{md_count} files, {dir_count} directories" + (" (INDEX.md present)" if has_index else " (WARNING: no root INDEX.md)"),
    }


def check_heartbeat() -> dict:
    """When did the heartbeat last run?"""
    if not HEARTBEAT_LOG.exists():
        return {"ok": None, "detail": "No heartbeat log found (may not be configured)"}

    try:
        content = HEARTBEAT_LOG.read_text()
        lines = content.strip().splitlines()
        if not lines:
            return {"ok": None, "detail": "Heartbeat log is empty"}

        # Find most recent timestamp
        date_re = re.compile(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2})")
        latest = None
        for line in reversed(lines[-50:]):
            match = date_re.search(line)
            if match:
                try:
                    latest = datetime.strptime(match.group(1).replace("T", " "), "%Y-%m-%d %H:%M")
                    break
                except ValueError:
                    continue

        if not latest:
            return {"ok": None, "detail": f"Log has {len(lines)} lines but no parseable timestamp"}

        delta = datetime.now() - latest
        hours = delta.total_seconds() / 3600
        ok = hours < 24
        return {
            "ok": ok,
            "detail": f"Last run: {latest.strftime('%Y-%m-%d %H:%M')} ({hours:.1f}h ago)",
        }
    except Exception as e:
        return {"ok": False, "detail": f"Error reading heartbeat log: {e}"}


def check_sessions() -> dict:
    """How many sessions exist? How many are recent (last 24h)?"""
    if not SESSIONS_DIR.exists():
        return {"ok": None, "detail": "No sessions directory"}

    logs = list(SESSIONS_DIR.glob("conversation_*.log"))
    total = len(logs)
    if total == 0:
        return {"ok": None, "detail": "No session logs found"}

    cutoff = datetime.now() - timedelta(hours=24)
    recent = 0
    for f in logs:
        try:
            mtime = datetime.fromtimestamp(f.stat().st_mtime)
            if mtime > cutoff:
                recent += 1
        except OSError:
            continue

    # Check for clean logs (processed sessions)
    clean_logs = list(SESSIONS_DIR.glob("conversation_*.clean.log"))

    return {
        "ok": True,
        "detail": f"{total} total, {recent} in last 24h, {len(clean_logs)} cleaned",
    }


def check_reading_queue() -> dict:
    """What is the current reading queue position?"""
    queue_path = WIKI_DIR / "reading-notes" / "queue.md"
    alt_path = WIKI_DIR / "reading-notes" / "INDEX.md"

    target = queue_path if queue_path.exists() else (alt_path if alt_path.exists() else None)
    if not target:
        return {"ok": None, "detail": "No reading queue or reading-notes found"}

    try:
        content = target.read_text()
        lines = [l.strip() for l in content.splitlines() if l.strip() and not l.startswith("#")]
        done = sum(1 for l in lines if "[x]" in l.lower())
        pending = sum(1 for l in lines if "[ ]" in l)
        return {
            "ok": True,
            "detail": f"{done} done, {pending} pending (from {target.name})",
        }
    except Exception:
        return {"ok": None, "detail": "Could not parse reading queue"}


def check_wiki_audit() -> dict:
    """Run wiki-audit --summary if available, or do a minimal check."""
    # Try running the wiki-audit tool
    audit_script = Path(__file__).parent.parent / "wiki-audit" / "wiki-audit.py"
    if audit_script.exists():
        try:
            env = os.environ.copy()
            env["FOXTRICH_HOME"] = str(HOME)
            result = subprocess.run(
                [sys.executable, str(audit_script), "--summary"],
                capture_output=True, text=True, timeout=10, env=env,
            )
            output = result.stdout.strip()
            if output:
                ok = "CLEAN" in output
                return {"ok": ok, "detail": output}
        except Exception:
            pass

    # Fallback: minimal check
    issues = 0
    if WIKI_DIR.exists():
        for dirpath, dirnames, filenames in os.walk(WIKI_DIR):
            dirnames[:] = [d for d in dirnames if d not in {".git", "__pycache__", ".pending"}]
            md_files = [f for f in filenames if f.endswith(".md")]
            has_content = bool(md_files) or bool(dirnames)
            if has_content and "INDEX.md" not in filenames:
                issues += 1

    if issues == 0:
        return {"ok": True, "detail": "Basic check: no missing INDEX.md"}
    else:
        return {"ok": False, "detail": f"Basic check: {issues} directories missing INDEX.md"}


# --- Output ---

def status_indicator(ok) -> str:
    """Return a text status indicator."""
    if ok is True:
        return "[OK]"
    elif ok is False:
        return "[!!]"
    else:
        return "[--]"


def print_dashboard(brief: bool = False):
    """Print the health dashboard."""
    checks = {
        "Wiki": check_wiki(),
        "Heartbeat": check_heartbeat(),
        "Sessions": check_sessions(),
        "Reading Queue": check_reading_queue(),
        "Wiki Audit": check_wiki_audit(),
    }

    if brief:
        issues = sum(1 for c in checks.values() if c["ok"] is False)
        unknowns = sum(1 for c in checks.values() if c["ok"] is None)
        if issues == 0:
            print(f"health: OK ({unknowns} unchecked)" if unknowns else "health: ALL OK")
        else:
            print(f"health: {issues} issues, {unknowns} unchecked")
        return

    print()
    print("=" * 60)
    print("  Foxtrich Health Dashboard")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  Home: {HOME}")
    print("=" * 60)
    print()

    for name, result in checks.items():
        indicator = status_indicator(result["ok"])
        print(f"  {indicator} {name:<16} {result['detail']}")

    print()

    # Overall
    issues = sum(1 for c in checks.values() if c["ok"] is False)
    if issues > 0:
        print(f"  {issues} issue(s) need attention.")
    else:
        print("  No issues detected.")
    print()


def main():
    brief = "--brief" in sys.argv
    print_dashboard(brief=brief)


if __name__ == "__main__":
    main()
