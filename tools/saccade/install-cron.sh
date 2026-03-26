#!/usr/bin/env bash
# Install saccade cron job — runs every 3 minutes
#
# Usage:
#   install-cron.sh                    # Interactive
#   install-cron.sh --non-interactive  # Silent install

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SACCADE_SCRIPT="$SCRIPT_DIR/saccade.py"
FOXTRICH_HOME="${FOXTRICH_HOME:-$HOME/.foxtrich}"
NON_INTERACTIVE=false

for arg in "$@"; do
    case "$arg" in
        --non-interactive) NON_INTERACTIVE=true ;;
    esac
done

if [[ ! -f "$SACCADE_SCRIPT" ]]; then
    echo "ERROR: saccade.py not found at $SACCADE_SCRIPT" >&2
    exit 1
fi

# Build cron line
CRON_SCHEDULE="*/3 * * * *"
CRON_CMD="FOXTRICH_HOME=\"$FOXTRICH_HOME\""

# Include API key if set
if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then
    CRON_CMD="$CRON_CMD ANTHROPIC_API_KEY=\"$ANTHROPIC_API_KEY\""
fi

CRON_CMD="$CRON_CMD python3 \"$SACCADE_SCRIPT\" >> \"$FOXTRICH_HOME/saccade/saccade-cron.log\" 2>&1"
CRON_LINE="$CRON_SCHEDULE $CRON_CMD # foxtrich-saccade"

# Check for existing entry
if crontab -l 2>/dev/null | grep -q "foxtrich-saccade"; then
    if [[ "$NON_INTERACTIVE" == "true" ]]; then
        # Replace existing
        crontab -l 2>/dev/null | grep -v "foxtrich-saccade" | { cat; echo "$CRON_LINE"; } | crontab -
        echo "Updated saccade cron: every 3 minutes"
    else
        echo "Saccade cron job already exists:"
        crontab -l 2>/dev/null | grep "foxtrich-saccade"
        read -rp "Replace it? [y/N]: " replace
        if [[ "${replace,,}" == "y" ]]; then
            crontab -l 2>/dev/null | grep -v "foxtrich-saccade" | { cat; echo "$CRON_LINE"; } | crontab -
            echo "Updated."
        else
            echo "Kept existing."
        fi
    fi
else
    (crontab -l 2>/dev/null; echo "$CRON_LINE") | crontab -
    echo "Installed saccade cron: every 3 minutes"
fi
