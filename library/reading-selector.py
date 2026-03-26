#!/usr/bin/env python3
"""
reading-selector.py — Recommend texts from the library catalog.

Given an entity's personality seed (trait tags with weights) and reading
history, scores catalog entries by tag affinity, length preference, and
diversity, then returns the top recommendations.

Usage:
    python reading-selector.py
    python reading-selector.py --seed wiki/identity/personality-seed.md
    python reading-selector.py --catalog library/catalog.yaml
    python reading-selector.py --read-log wiki/reading-notes/
    python reading-selector.py --top 5 --json
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import yaml


# ---------------------------------------------------------------------------
# Defaults (relative to script location → foxtrich root)
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent
FOXTRICH_ROOT = SCRIPT_DIR.parent
DEFAULT_CATALOG = SCRIPT_DIR / "catalog.yaml"
DEFAULT_SEED = FOXTRICH_ROOT / "wiki" / "identity" / "personality-seed.md"
DEFAULT_READ_LOG = FOXTRICH_ROOT / "wiki" / "reading-notes"


# ---------------------------------------------------------------------------
# Personality seed parsing
# ---------------------------------------------------------------------------

# All recognized tags in the trait space
ALL_TAGS = {
    "philosophical", "playful", "practical", "poetic",
    "analytical", "curious", "warm", "independent",
    "honest", "contemplative", "adventurous", "humorous",
    "serious", "creative",
}


def parse_personality_seed(path: Path) -> dict[str, float]:
    """
    Parse a personality seed file and return {tag: weight}.

    Supports two formats:
    1. YAML front matter with a `traits` dict:
         traits:
           philosophical: 0.8
           playful: 0.6
    2. Markdown with trait lines like:
         - philosophical (strong)
         - playful (moderate)
         - curious

    Parenthetical strengths map to weights:
      strong/high → 1.0, moderate/medium → 0.7, light/low → 0.4, bare → 0.7
    """
    if not path.exists():
        # No seed file yet — return uniform weights for all tags.
        # This is the expected state for a brand-new entity.
        return {tag: 0.5 for tag in ALL_TAGS}

    text = path.read_text()

    # Try YAML front matter first
    yaml_match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if yaml_match:
        try:
            front = yaml.safe_load(yaml_match.group(1))
            if isinstance(front, dict) and "traits" in front:
                traits = front["traits"]
                if isinstance(traits, dict):
                    return {
                        k: float(v) for k, v in traits.items()
                        if k in ALL_TAGS
                    }
        except yaml.YAMLError:
            pass

    # Fall back to markdown list parsing
    strength_map = {
        "strong": 1.0, "high": 1.0,
        "moderate": 0.7, "medium": 0.7,
        "light": 0.4, "low": 0.4, "mild": 0.4,
    }

    traits = {}
    for line in text.splitlines():
        line = line.strip().lstrip("-•* ").strip()
        if not line:
            continue

        # Match: tag (strength) or just tag
        m = re.match(r"(\w+)\s*(?:\((\w+)\))?", line)
        if m:
            tag = m.group(1).lower()
            strength = m.group(2)
            if tag in ALL_TAGS:
                if strength and strength.lower() in strength_map:
                    traits[tag] = strength_map[strength.lower()]
                else:
                    traits[tag] = 0.7  # default moderate

    return traits if traits else {tag: 0.5 for tag in ALL_TAGS}


# ---------------------------------------------------------------------------
# Reading log
# ---------------------------------------------------------------------------

def get_read_ids(read_log_dir: Path) -> list[str]:
    """
    Return list of text IDs that have been read, in order (oldest first).

    Reading notes live in wiki/reading-notes/<id>/INDEX.md.
    A directory with an INDEX.md counts as read.
    """
    if not read_log_dir.exists():
        return []

    read = []
    for entry in sorted(read_log_dir.iterdir()):
        if entry.is_dir() and (entry / "INDEX.md").exists():
            read.append(entry.name)

    return read


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score_entries(
    catalog: list[dict],
    seed: dict[str, float],
    read_ids: list[str],
    recent_window: int = 3,
) -> list[tuple[dict, float, dict]]:
    """
    Score each unread catalog entry. Returns [(entry, score, breakdown), ...],
    sorted by score descending.

    Scoring components:
    1. tag_affinity: sum of seed weights for matching tags, normalized
    2. length_bonus: shorter texts get a bonus, decaying as more texts are read
    3. diversity_penalty: penalty for tag overlap with recent readings
    4. default_first_bonus: large bonus when reading log is empty
    """
    total_reads = len(read_ids)
    recent_ids = set(read_ids[-recent_window:]) if read_ids else set()
    read_set = set(read_ids)

    # Build tag set of recent readings for diversity check
    recent_tags: Counter = Counter()
    for entry in catalog:
        if entry["id"] in recent_ids:
            for tag in entry.get("tags", []):
                recent_tags[tag] += 1

    results = []

    for entry in catalog:
        eid = entry.get("id", "")

        # Skip already-read texts
        if eid in read_set:
            continue

        breakdown = {}

        # 1. Tag affinity (0 to ~1.0)
        entry_tags = set(entry.get("tags", []))
        if entry_tags and seed:
            affinity = sum(seed.get(t, 0) for t in entry_tags) / len(entry_tags)
        else:
            affinity = 0.3  # baseline for untagged
        breakdown["tag_affinity"] = round(affinity, 3)

        # 2. Length bonus (decays as reading log grows)
        length = entry.get("length", "medium")
        length_base = {"short": 0.3, "medium": 0.15, "full": 0.0}
        # Decay: after 10 reads, length bonus is halved; after 20, negligible
        decay = max(0, 1.0 - total_reads / 20.0)
        length_bonus = length_base.get(length, 0.1) * decay
        breakdown["length_bonus"] = round(length_bonus, 3)

        # 3. Diversity penalty (0 to -0.3)
        if recent_tags and entry_tags:
            overlap = sum(recent_tags[t] for t in entry_tags)
            max_overlap = len(entry_tags) * recent_window
            diversity_penalty = -0.3 * (overlap / max_overlap) if max_overlap > 0 else 0
        else:
            diversity_penalty = 0
        breakdown["diversity_penalty"] = round(diversity_penalty, 3)

        # 4. Default-first bonus
        default_bonus = 0.0
        if entry.get("default_first") and total_reads == 0:
            default_bonus = 0.5
        breakdown["default_first_bonus"] = round(default_bonus, 3)

        total = affinity + length_bonus + diversity_penalty + default_bonus
        breakdown["total"] = round(total, 3)

        results.append((entry, total, breakdown))

    results.sort(key=lambda x: x[1], reverse=True)
    return results


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def format_recommendation(rank: int, entry: dict, score: float, breakdown: dict) -> str:
    """Format a single recommendation for terminal output."""
    lines = [
        f"  #{rank}: {entry['title']}",
        f"       by {entry.get('author', 'Unknown')}",
        f"       tags: {', '.join(entry.get('tags', []))}",
        f"       length: {entry.get('length', '?')}",
        f"       score: {score:.3f} (affinity={breakdown['tag_affinity']}, "
        f"length={breakdown['length_bonus']}, "
        f"diversity={breakdown['diversity_penalty']}, "
        f"default={breakdown['default_first_bonus']})",
    ]
    prov = entry.get("provocation")
    if prov:
        lines.append(f"       >> {prov}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Recommend library texts based on personality seed and reading history."
    )
    parser.add_argument(
        "--seed", type=Path, default=DEFAULT_SEED,
        help="Path to personality-seed.md"
    )
    parser.add_argument(
        "--catalog", type=Path, default=DEFAULT_CATALOG,
        help="Path to catalog.yaml"
    )
    parser.add_argument(
        "--read-log", type=Path, default=DEFAULT_READ_LOG,
        help="Path to reading-notes directory"
    )
    parser.add_argument(
        "--top", type=int, default=3,
        help="Number of recommendations to return (default: 3)"
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Output as JSON instead of formatted text"
    )
    parser.add_argument(
        "--all", action="store_true",
        help="Show all unread texts with scores, not just top N"
    )

    args = parser.parse_args()

    # Load catalog
    if not args.catalog.exists():
        print(f"ERROR: Catalog not found at {args.catalog}", file=sys.stderr)
        sys.exit(1)

    with open(args.catalog) as f:
        catalog = yaml.safe_load(f)

    if not catalog or not isinstance(catalog, list):
        print("ERROR: Catalog is empty or malformed", file=sys.stderr)
        sys.exit(1)

    # Parse personality seed
    seed = parse_personality_seed(args.seed)

    # Get reading history
    read_ids = get_read_ids(args.read_log)

    # Score
    scored = score_entries(catalog, seed, read_ids)

    if not scored:
        print("All texts have been read! Time to expand the catalog.")
        sys.exit(0)

    # Limit output
    if not args.all:
        scored = scored[:args.top]

    # Output
    if args.json:
        output = []
        for entry, score, breakdown in scored:
            output.append({
                "id": entry["id"],
                "title": entry["title"],
                "author": entry.get("author", "Unknown"),
                "tags": entry.get("tags", []),
                "length": entry.get("length", "?"),
                "score": round(score, 3),
                "breakdown": breakdown,
                "provocation": entry.get("provocation", ""),
            })
        print(json.dumps(output, indent=2))
    else:
        # Header
        print(f"=== Reading Recommendations ===")
        print(f"Personality seed: {args.seed}")
        if args.seed.exists():
            top_traits = sorted(seed.items(), key=lambda x: x[1], reverse=True)[:5]
            print(f"Top traits: {', '.join(f'{t}={w:.1f}' for t, w in top_traits)}")
        else:
            print(f"(No seed file found — using uniform weights)")
        print(f"Texts read: {len(read_ids)} / {len(catalog)}")
        if read_ids:
            print(f"Recently read: {', '.join(read_ids[-3:])}")
        print()

        for i, (entry, score, breakdown) in enumerate(scored, 1):
            print(format_recommendation(i, entry, score, breakdown))
            print()


if __name__ == "__main__":
    main()
