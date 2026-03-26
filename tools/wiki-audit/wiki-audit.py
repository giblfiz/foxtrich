#!/usr/bin/env python3
"""wiki-audit: Zero-LLM wiki health checker for Foxtrich wikis.

Walks the wiki tree and reports structural issues. No external dependencies.
Designed to run cheaply (no LLM calls) as a gatekeeper or diagnostic.

Usage:
    wiki-audit.py              # Full report
    wiki-audit.py --summary    # One-line summary (for heartbeat gatekeeper)
    wiki-audit.py --json       # Output as JSON
    wiki-audit.py --oversized  # INDEX.md files over 100 lines
    wiki-audit.py --missing    # Folders missing INDEX.md or METADATA.md
    wiki-audit.py --broken     # Broken crosslinks (links to nonexistent nodes)
    wiki-audit.py --orphans    # Nodes with no incoming crosslinks

Environment:
    FOXTRICH_HOME   Base directory (default: ~/.foxtrich)
    The wiki is at FOXTRICH_HOME/wiki/
"""

import os
import sys
import re
import json
from pathlib import Path
from datetime import datetime

# --- Configuration ---

def get_wiki_root() -> Path:
    """Resolve wiki root from FOXTRICH_HOME or default."""
    home = os.environ.get("FOXTRICH_HOME", os.path.expanduser("~/.foxtrich"))
    return Path(home) / "wiki"

WIKI_ROOT = get_wiki_root()
INDEX_MAX_LINES = 100

# Directories to skip entirely
SKIP_DIRS = {".git", "__pycache__", ".pending"}
# Files that are structural, not content nodes
SKIP_FILES = {"METADATA.md", "SOURCES.md"}


# --- Tree Walker ---

def walk_wiki():
    """Walk wiki tree, yielding (dirpath, subdirs, md_files) tuples."""
    if not WIKI_ROOT.exists():
        return
    for dirpath, dirnames, filenames in os.walk(WIKI_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        d = Path(dirpath)
        md_files = sorted(f for f in filenames if f.endswith(".md") and f not in SKIP_FILES)
        yield d, dirnames, md_files


# --- Checks ---

def check_missing_index():
    """Folders with content (files or subdirs) but no INDEX.md."""
    results = []
    for dirpath, subdirs, md_files in walk_wiki():
        content_files = [f for f in md_files if f != "INDEX.md"]
        has_content = bool(content_files) or bool(subdirs)
        has_index = "INDEX.md" in md_files
        if has_content and not has_index:
            results.append(str(dirpath.relative_to(WIKI_ROOT)))
    return results


def check_missing_metadata():
    """Folders with content but no METADATA.md."""
    results = []
    for dirpath, subdirs, md_files in walk_wiki():
        content_files = [f for f in md_files if f not in ("INDEX.md", "METADATA.md")]
        has_content = bool(content_files) or bool(subdirs)
        has_metadata = (dirpath / "METADATA.md").exists()
        if has_content and not has_metadata:
            results.append(str(dirpath.relative_to(WIKI_ROOT)))
    return results


def check_oversized():
    """INDEX.md files exceeding the line threshold."""
    results = []
    for dirpath, subdirs, md_files in walk_wiki():
        if "INDEX.md" not in md_files:
            continue
        filepath = dirpath / "INDEX.md"
        try:
            lines = len(filepath.read_text().splitlines())
        except Exception:
            continue
        if lines > INDEX_MAX_LINES:
            rel = str(filepath.relative_to(WIKI_ROOT))
            results.append({
                "file": rel,
                "lines": lines,
                "threshold": INDEX_MAX_LINES,
                "overage": lines - INDEX_MAX_LINES,
            })
    results.sort(key=lambda x: x["overage"], reverse=True)
    return results


def check_broken_links():
    """Markdown links pointing to nonexistent local files."""
    results = []
    link_re = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
    for dirpath, subdirs, md_files in walk_wiki():
        for f in md_files:
            filepath = dirpath / f
            try:
                content = filepath.read_text()
            except Exception:
                continue
            for text, target in link_re.findall(content):
                # Skip URLs, anchors, mailto
                if target.startswith(("http", "#", "mailto")):
                    continue
                target_clean = target.split("#")[0]
                if not target_clean:
                    continue
                target_path = (dirpath / target_clean).resolve()
                if not target_path.exists():
                    rel = str(filepath.relative_to(WIKI_ROOT))
                    results.append(f"{rel} -> {target}")
    return results


def check_orphans():
    """Non-INDEX nodes with no crosslinks (See Also, Children, related links)."""
    results = []
    for dirpath, subdirs, md_files in walk_wiki():
        for f in md_files:
            if f in ("INDEX.md", "METADATA.md", "SOURCES.md"):
                continue
            filepath = dirpath / f
            try:
                content = filepath.read_text()
                lines = content.splitlines()
            except Exception:
                continue
            # Skip tiny stubs
            if len(lines) < 6:
                continue
            content_lower = content.lower()
            has_links = any(phrase in content_lower for phrase in
                           ["see also", "## children", "## related", "## links",
                            "cross-link", "crosslink"])
            # Check for typed crosslinks (rel:depends-on, rel:extends, etc.)
            if not has_links:
                has_links = bool(re.search(
                    r"rel:(depends-on|supersedes|extends|inspired-by|contradicts)", content))
            # Check for any relative markdown links
            if not has_links:
                rel_links = re.findall(r"\]\((?!http)(?!#)(?!mailto)([^)]+)\)", content)
                has_links = len(rel_links) > 0
            if not has_links:
                results.append(str(filepath.relative_to(WIKI_ROOT)))
    return results


def check_empty_reading_notes():
    """Reading-notes nodes that exist but have no real content. Flagged, not an error."""
    results = []
    reading_dir = WIKI_ROOT / "reading-notes"
    if not reading_dir.exists():
        return results
    for dirpath, subdirs, md_files in os.walk(reading_dir):
        dirpath = Path(dirpath)
        for f in [x for x in os.listdir(dirpath) if x.endswith(".md") and x not in SKIP_FILES]:
            filepath = dirpath / f
            try:
                content = filepath.read_text().strip()
                # Strip headers and whitespace — is there substance?
                substance = re.sub(r"^#+\s.*$", "", content, flags=re.MULTILINE).strip()
                if len(substance) < 50:
                    rel = str(filepath.relative_to(WIKI_ROOT))
                    results.append(rel)
            except Exception:
                continue
    return results


# --- Reporting ---

def full_report():
    """Run all checks and return structured results."""
    return {
        "missing_index": check_missing_index(),
        "missing_metadata": check_missing_metadata(),
        "oversized": check_oversized(),
        "broken_links": check_broken_links(),
        "orphans": check_orphans(),
        "empty_reading_notes": check_empty_reading_notes(),
    }


def print_report(report):
    """Print a human-readable report."""
    # Count real issues (empty reading notes are just flags)
    issue_keys = ["missing_index", "missing_metadata", "oversized", "broken_links", "orphans"]
    total = sum(len(report[k]) for k in issue_keys)
    flags = len(report.get("empty_reading_notes", []))

    if total == 0 and flags == 0:
        print("Wiki is healthy. No issues found.")
        return

    print(f"Wiki Audit -- {total} issues, {flags} flags\n")

    sections = [
        ("missing_index", "Missing INDEX.md",
         "Folders with content but no orientation frame:"),
        ("missing_metadata", "Missing METADATA.md",
         "Folders with no access tracking:"),
        ("oversized", "Oversized INDEX Files",
         f"INDEX.md files over {INDEX_MAX_LINES} lines:"),
        ("broken_links", "Broken Links",
         "Markdown links pointing to nonexistent targets:"),
        ("orphans", "Orphan Nodes",
         "Content nodes with no crosslinks:"),
        ("empty_reading_notes", "Empty Reading Notes (flag)",
         "Reading note stubs with little substance:"),
    ]

    for key, title, desc in sections:
        items = report[key]
        if not items:
            continue
        print(f"--- {title} ({len(items)}) ---")
        print(desc)
        for item in items:
            if isinstance(item, dict):
                print(f"  {item['file']}: {item['lines']} lines "
                      f"(limit {item['threshold']}, +{item['overage']})")
            else:
                print(f"  {item}")
        print()


def summary_line(report):
    """One-line summary for gatekeeper use."""
    issue_keys = ["missing_index", "missing_metadata", "oversized", "broken_links", "orphans"]
    counts = {k: len(report[k]) for k in issue_keys}
    total = sum(counts.values())
    if total == 0:
        print("wiki-audit: CLEAN")
    else:
        parts = [f"{v} {k.replace('_', '-')}" for k, v in counts.items() if v > 0]
        print(f"wiki-audit: {total} issues ({', '.join(parts)})")


# --- Main ---

def main():
    if not WIKI_ROOT.exists():
        print(f"Error: Wiki directory not found at {WIKI_ROOT}", file=sys.stderr)
        print("Set FOXTRICH_HOME or create the wiki directory.", file=sys.stderr)
        sys.exit(1)

    args = sys.argv[1:]

    # Single-check modes
    if "--missing" in args:
        missing_idx = check_missing_index()
        missing_meta = check_missing_metadata()
        for item in missing_idx:
            print(f"  missing INDEX.md: {item}")
        for item in missing_meta:
            print(f"  missing METADATA.md: {item}")
        if not missing_idx and not missing_meta:
            print("No missing structural files.")
        return

    if "--oversized" in args:
        items = check_oversized()
        for item in items:
            print(f"  {item['file']}: {item['lines']} lines (+{item['overage']})")
        if not items:
            print("No oversized INDEX files.")
        return

    if "--broken" in args:
        items = check_broken_links()
        for item in items:
            print(f"  {item}")
        if not items:
            print("No broken links.")
        return

    if "--orphans" in args:
        items = check_orphans()
        for item in items:
            print(f"  {item}")
        if not items:
            print("No orphan nodes.")
        return

    # Full report modes
    report = full_report()

    if "--json" in args:
        print(json.dumps(report, indent=2, default=str))
    elif "--summary" in args:
        summary_line(report)
    else:
        print_report(report)


if __name__ == "__main__":
    main()
