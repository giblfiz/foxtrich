#!/usr/bin/env bash
#
# fetch-library.sh — Download texts from catalog.yaml into texts/
#
# Reads the library catalog and downloads each source URL.
# Creates texts/<id>.txt for each entry.
# Skips files that already exist (use --force to re-download).
# Requires: python3 with PyYAML, curl.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CATALOG="${SCRIPT_DIR}/catalog.yaml"
TEXT_DIR="${SCRIPT_DIR}/texts"

FORCE=false
VERBOSE=false

usage() {
    echo "Usage: fetch-library.sh [OPTIONS]"
    echo ""
    echo "Download texts from the library catalog."
    echo ""
    echo "Options:"
    echo "  --force     Re-download files that already exist"
    echo "  --verbose   Show detailed progress"
    echo "  --catalog   Path to catalog.yaml (default: ./catalog.yaml)"
    echo "  --output    Output directory (default: ./texts/)"
    echo "  --help      Show this help"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --force)   FORCE=true; shift ;;
        --verbose) VERBOSE=true; shift ;;
        --catalog) CATALOG="$2"; shift 2 ;;
        --output)  TEXT_DIR="$2"; shift 2 ;;
        --help)    usage; exit 0 ;;
        *)         echo "Unknown option: $1"; usage; exit 1 ;;
    esac
done

if [[ ! -f "$CATALOG" ]]; then
    echo "ERROR: Catalog not found at $CATALOG"
    exit 1
fi

# Check dependencies
if ! python3 -c "import yaml" 2>/dev/null; then
    echo "ERROR: python3 with PyYAML is required. Install with: pip install pyyaml"
    exit 1
fi

if ! command -v curl &>/dev/null; then
    echo "ERROR: curl is required."
    exit 1
fi

mkdir -p "$TEXT_DIR"

# Parse catalog with Python, emit id|source|title lines
entries=$(python3 -c "
import yaml, sys
with open('$CATALOG') as f:
    catalog = yaml.safe_load(f)
for entry in catalog:
    eid = entry.get('id', '')
    source = entry.get('source', '')
    title = entry.get('title', '')
    print(f'{eid}|{source}|{title}')
")

total=$(echo "$entries" | wc -l)
downloaded=0
skipped=0
failed=0
current=0

echo "=== Foxtrich Library Fetch ==="
echo "Catalog: $CATALOG"
echo "Output:  $TEXT_DIR"
echo "Entries: $total"
echo ""

while IFS='|' read -r eid source title; do
    current=$((current + 1))

    if [[ -z "$eid" || -z "$source" ]]; then
        echo "[$current/$total] SKIP (missing id or source)"
        skipped=$((skipped + 1))
        continue
    fi

    outfile="${TEXT_DIR}/${eid}.txt"

    if [[ -f "$outfile" && "$FORCE" != "true" ]]; then
        if $VERBOSE; then
            echo "[$current/$total] EXISTS  $eid — $title"
        fi
        skipped=$((skipped + 1))
        continue
    fi

    echo -n "[$current/$total] FETCH   $eid — $title ... "

    # Download with timeout and retry
    if curl -sS --fail --max-time 120 --retry 2 --retry-delay 5 \
         -o "$outfile" "$source" 2>/tmp/fetch-library-err; then
        size=$(wc -c < "$outfile")
        echo "OK ($(numfmt --to=iec "$size" 2>/dev/null || echo "${size}B"))"
        downloaded=$((downloaded + 1))
    else
        err=$(cat /tmp/fetch-library-err 2>/dev/null || echo "unknown error")
        echo "FAILED ($err)"
        rm -f "$outfile"
        failed=$((failed + 1))
    fi

    # Be polite to Gutenberg — small delay between requests
    sleep 1

done <<< "$entries"

echo ""
echo "=== Summary ==="
echo "Downloaded: $downloaded"
echo "Skipped:   $skipped (already exist)"
echo "Failed:    $failed"
echo "Total:     $total"

if [[ $failed -gt 0 ]]; then
    echo ""
    echo "WARNING: $failed downloads failed. Re-run with --verbose for details."
    exit 1
fi
