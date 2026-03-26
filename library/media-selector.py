#!/usr/bin/env python3
"""
media-selector.py — Recommend texts and/or movies from the library catalogs.

Given an entity's personality seed (trait tags with weights) and consumption
history (reading log + viewing log), scores catalog entries by tag affinity,
length preference, and diversity, then returns the top recommendations.

Unified replacement for reading-selector.py that handles both media types.

Texts have: author, source
Movies have: director, year, transcript

Usage:
    python media-selector.py
    python media-selector.py --media-type video
    python media-selector.py --media-type text
    python media-selector.py --media-type both
    python media-selector.py --seed wiki/identity/personality-seed.md
    python media-selector.py --text-catalog library/catalog.yaml
    python media-selector.py --video-catalog library/video-catalog.yaml
    python media-selector.py --read-log wiki/reading-notes/
    python media-selector.py --view-log wiki/viewing-notes/
    python media-selector.py --top 5 --json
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
DEFAULT_TEXT_CATALOG = SCRIPT_DIR / "catalog.yaml"
DEFAULT_VIDEO_CATALOG = SCRIPT_DIR / "video-catalog.yaml"
DEFAULT_SEED = FOXTRICH_ROOT / "wiki" / "identity" / "personality-seed.md"
DEFAULT_READ_LOG = FOXTRICH_ROOT / "wiki" / "reading-notes"
DEFAULT_VIEW_LOG = FOXTRICH_ROOT / "wiki" / "viewing-notes"


# ---------------------------------------------------------------------------
# Personality seed parsing
# ---------------------------------------------------------------------------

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

        m = re.match(r"(\w+)\s*(?:\((\w+)\))?", line)
        if m:
            tag = m.group(1).lower()
            strength = m.group(2)
            if tag in ALL_TAGS:
                if strength and strength.lower() in strength_map:
                    traits[tag] = strength_map[strength.lower()]
                else:
                    traits[tag] = 0.7

    return traits if traits else {tag: 0.5 for tag in ALL_TAGS}


# ---------------------------------------------------------------------------
# Consumption log
# ---------------------------------------------------------------------------

def get_consumed_ids(log_dir: Path) -> list[str]:
    """
    Return list of item IDs that have been consumed, in order (oldest first).

    Notes live in <log_dir>/<id>/INDEX.md.
    A directory with an INDEX.md counts as consumed.
    """
    if not log_dir.exists():
        return []

    consumed = []
    for entry in sorted(log_dir.iterdir()):
        if entry.is_dir() and (entry / "INDEX.md").exists():
            consumed.append(entry.name)

    return consumed


# ---------------------------------------------------------------------------
# Catalog loading
# ---------------------------------------------------------------------------

def load_catalog(path: Path, media_type_label: str) -> list[dict]:
    """Load a YAML catalog file. Tags each entry with media_type if not set."""
    if not path.exists():
        return []

    with open(path) as f:
        entries = yaml.safe_load(f)

    if not entries or not isinstance(entries, list):
        return []

    # Ensure every entry has a media_type
    for entry in entries:
        if "media_type" not in entry:
            entry["media_type"] = media_type_label

    return entries


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score_entries(
    catalog: list[dict],
    seed: dict[str, float],
    consumed_ids: list[str],
    recent_window: int = 3,
) -> list[tuple[dict, float, dict]]:
    """
    Score each unconsumed catalog entry. Returns [(entry, score, breakdown), ...],
    sorted by score descending.

    Scoring components:
    1. tag_affinity: sum of seed weights for matching tags, normalized
    2. length_bonus: shorter items score higher early, decaying as log grows
    3. diversity_penalty: penalty for tag overlap with recent items
    4. default_first_bonus: large bonus when log is empty
    """
    total_consumed = len(consumed_ids)
    recent_ids = set(consumed_ids[-recent_window:]) if consumed_ids else set()
    consumed_set = set(consumed_ids)

    # Build tag set of recent items for diversity check
    recent_tags: Counter = Counter()
    for entry in catalog:
        if entry["id"] in recent_ids:
            for tag in entry.get("tags", []):
                recent_tags[tag] += 1

    results = []

    for entry in catalog:
        eid = entry.get("id", "")

        # Skip already-consumed items
        if eid in consumed_set:
            continue

        breakdown = {}

        # 1. Tag affinity (0 to ~1.0)
        entry_tags = set(entry.get("tags", []))
        if entry_tags and seed:
            affinity = sum(seed.get(t, 0) for t in entry_tags) / len(entry_tags)
        else:
            affinity = 0.3
        breakdown["tag_affinity"] = round(affinity, 3)

        # 2. Length bonus (decays as consumption grows)
        length = entry.get("length", "medium")
        length_base = {"short": 0.3, "medium": 0.15, "full": 0.0}
        decay = max(0, 1.0 - total_consumed / 20.0)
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
        if entry.get("default_first") and total_consumed == 0:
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
    media_type = entry.get("media_type", "text")
    media_label = media_type.upper()

    lines = [
        f"  #{rank}: [{media_label}] {entry['title']}",
    ]

    # Display creator info based on media type
    if media_type == "video":
        director = entry.get("director", "Unknown")
        year = entry.get("year", "")
        lines.append(f"       dir. {director} ({year})")
    else:
        lines.append(f"       by {entry.get('author', 'Unknown')}")

    lines.extend([
        f"       tags: {', '.join(entry.get('tags', []))}",
        f"       length: {entry.get('length', '?')}",
        f"       score: {score:.3f} (affinity={breakdown['tag_affinity']}, "
        f"length={breakdown['length_bonus']}, "
        f"diversity={breakdown['diversity_penalty']}, "
        f"default={breakdown['default_first_bonus']})",
    ])
    prov = entry.get("provocation")
    if prov:
        lines.append(f"       >> {prov}")
    return "\n".join(lines)


def entry_to_json(entry: dict, score: float, breakdown: dict) -> dict:
    """Convert an entry to JSON-serializable dict, handling both media types."""
    result = {
        "id": entry["id"],
        "title": entry["title"],
        "tags": entry.get("tags", []),
        "length": entry.get("length", "?"),
        "media_type": entry.get("media_type", "text"),
        "score": round(score, 3),
        "breakdown": breakdown,
        "provocation": entry.get("provocation", ""),
    }

    # Add type-specific fields
    if entry.get("media_type") == "video":
        result["director"] = entry.get("director", "Unknown")
        result["year"] = entry.get("year", "")
        result["transcript"] = entry.get("transcript", "")
    else:
        result["author"] = entry.get("author", "Unknown")
        result["source"] = entry.get("source", "")

    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Recommend library media (texts and/or movies) based on personality seed and consumption history."
    )
    parser.add_argument(
        "--seed", type=Path, default=DEFAULT_SEED,
        help="Path to personality-seed.md"
    )
    parser.add_argument(
        "--text-catalog", type=Path, default=DEFAULT_TEXT_CATALOG,
        help="Path to text catalog.yaml"
    )
    parser.add_argument(
        "--video-catalog", type=Path, default=DEFAULT_VIDEO_CATALOG,
        help="Path to video-catalog.yaml"
    )
    parser.add_argument(
        "--read-log", type=Path, default=DEFAULT_READ_LOG,
        help="Path to reading-notes directory"
    )
    parser.add_argument(
        "--view-log", type=Path, default=DEFAULT_VIEW_LOG,
        help="Path to viewing-notes directory"
    )
    parser.add_argument(
        "--media-type", choices=["text", "video", "both"], default="both",
        help="Which media types to recommend from (default: both)"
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
        help="Show all unconsumed items with scores, not just top N"
    )

    args = parser.parse_args()

    # Build combined catalog based on media-type selection
    catalog = []

    if args.media_type in ("text", "both"):
        text_entries = load_catalog(args.text_catalog, "text")
        if not text_entries and args.media_type == "text":
            print(f"ERROR: Text catalog not found or empty at {args.text_catalog}", file=sys.stderr)
            sys.exit(1)
        catalog.extend(text_entries)

    if args.media_type in ("video", "both"):
        video_entries = load_catalog(args.video_catalog, "video")
        if not video_entries and args.media_type == "video":
            print(f"ERROR: Video catalog not found or empty at {args.video_catalog}", file=sys.stderr)
            sys.exit(1)
        catalog.extend(video_entries)

    if not catalog:
        print("ERROR: No catalog entries loaded", file=sys.stderr)
        sys.exit(1)

    # Parse personality seed
    seed = parse_personality_seed(args.seed)

    # Get consumption history — combine reading and viewing logs
    consumed_ids = []
    if args.media_type in ("text", "both"):
        consumed_ids.extend(get_consumed_ids(args.read_log))
    if args.media_type in ("video", "both"):
        consumed_ids.extend(get_consumed_ids(args.view_log))

    # Score
    scored = score_entries(catalog, seed, consumed_ids)

    if not scored:
        print("All items have been consumed! Time to expand the catalogs.")
        sys.exit(0)

    # Limit output
    if not args.all:
        scored = scored[:args.top]

    # Output
    if args.json:
        output = [entry_to_json(entry, score, breakdown) for entry, score, breakdown in scored]
        print(json.dumps(output, indent=2))
    else:
        # Header
        media_label = {"text": "Text", "video": "Movie", "both": "Text + Movie"}[args.media_type]
        print(f"=== {media_label} Recommendations ===")
        print(f"Personality seed: {args.seed}")
        if args.seed.exists():
            top_traits = sorted(seed.items(), key=lambda x: x[1], reverse=True)[:5]
            print(f"Top traits: {', '.join(f'{t}={w:.1f}' for t, w in top_traits)}")
        else:
            print(f"(No seed file found — using uniform weights)")

        total_catalog = len(catalog)
        total_consumed = len(consumed_ids)
        print(f"Items consumed: {total_consumed} / {total_catalog}")
        if consumed_ids:
            print(f"Recently consumed: {', '.join(consumed_ids[-3:])}")
        print()

        for i, (entry, score, breakdown) in enumerate(scored, 1):
            print(format_recommendation(i, entry, score, breakdown))
            print()


if __name__ == "__main__":
    main()
