#!/bin/bash
#
# fetch-transcripts.sh — Check which movie transcripts are missing from library/movies/
#
# Unlike fetch-library.sh (which auto-downloads from Project Gutenberg), this script
# does NOT auto-download. Movie transcripts have different copyright considerations
# than public-domain texts. The operator must source transcripts themselves.
#
# Usage:
#   ./fetch-transcripts.sh          # Check for missing transcripts
#   ./fetch-transcripts.sh --quiet  # Just list missing filenames, no instructions

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CATALOG="$SCRIPT_DIR/video-catalog.yaml"
MOVIES_DIR="$SCRIPT_DIR/movies"

QUIET=false
if [[ "${1:-}" == "--quiet" ]]; then
    QUIET=true
fi

# Check dependencies
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 required" >&2
    exit 1
fi

# Ensure movies directory exists
mkdir -p "$MOVIES_DIR"

# Extract transcript paths from the catalog using inline Python
# (avoids dependency on yq or other YAML CLI tools)
TRANSCRIPTS=$(python3 -c "
import yaml, sys
with open('$CATALOG') as f:
    entries = yaml.safe_load(f)
if entries:
    for e in entries:
        t = e.get('transcript', '')
        if t:
            print(t)
" 2>/dev/null)

if [[ -z "$TRANSCRIPTS" ]]; then
    echo "No transcripts listed in $CATALOG"
    exit 0
fi

MISSING=()
PRESENT=()

while IFS= read -r transcript_path; do
    full_path="$SCRIPT_DIR/$transcript_path"
    if [[ -f "$full_path" ]]; then
        PRESENT+=("$transcript_path")
    else
        MISSING+=("$transcript_path")
    fi
done <<< "$TRANSCRIPTS"

TOTAL=$(( ${#PRESENT[@]} + ${#MISSING[@]} ))

if $QUIET; then
    for m in "${MISSING[@]}"; do
        echo "$m"
    done
    exit 0
fi

echo "=== Foxtrich Movie Transcript Status ==="
echo "Total in catalog: $TOTAL"
echo "Present:          ${#PRESENT[@]}"
echo "Missing:          ${#MISSING[@]}"
echo

if [[ ${#MISSING[@]} -eq 0 ]]; then
    echo "All transcripts present. Library is complete."
    exit 0
fi

echo "Missing transcripts:"
echo
for m in "${MISSING[@]}"; do
    filename=$(basename "$m" .txt)
    # Convert underscore-separated name to search-friendly form
    search_name=$(echo "$filename" | tr '_' ' ')
    echo "  $m"
    echo "    Search: https://subslikescript.com/search?q=$(echo "$search_name" | sed 's/ /+/g')"
    echo
done

echo "--- Instructions ---"
echo
echo "1. Visit subslikescript.com (or similar transcript source)"
echo "2. Search for each film title"
echo "3. Copy the full transcript text"
echo "4. Save as plain text to: $MOVIES_DIR/<filename>.txt"
echo "5. The filename must match the 'transcript' field in video-catalog.yaml"
echo
echo "Note: Transcripts are NOT auto-downloaded. Film transcripts have different"
echo "copyright considerations than Project Gutenberg texts. The operator is"
echo "responsible for sourcing transcripts in compliance with applicable law."
