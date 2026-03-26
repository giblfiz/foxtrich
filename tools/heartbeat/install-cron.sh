#!/usr/bin/env bash
#
# Foxtrich Heartbeat — Cron Installer
#
# Installs a cron job to run the heartbeat at the appropriate interval
# for the configured mode.
#
# Usage:
#   install-cron.sh                    # Install with current FOXTRICH_HEARTBEAT_MODE
#   install-cron.sh session-only       # Override mode
#   install-cron.sh breathing
#   install-cron.sh full
#   install-cron.sh --remove           # Remove the heartbeat cron job
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HEARTBEAT_PY="${SCRIPT_DIR}/heartbeat.py"
FOXTRICH_HOME="${FOXTRICH_HOME:-$HOME/.foxtrich}"

# ============================================================================
# Validation
# ============================================================================

if [[ ! -f "$HEARTBEAT_PY" ]]; then
    echo "ERROR: heartbeat.py not found at ${HEARTBEAT_PY}" >&2
    exit 1
fi

if [[ -z "${ANTHROPIC_API_KEY:-}" ]]; then
    if [[ "$NON_INTERACTIVE" == "true" ]]; then
        echo "WARNING: ANTHROPIC_API_KEY not set. Cron will need it from shell profile."
    else
        echo "WARNING: ANTHROPIC_API_KEY is not set in the current environment."
        echo "The cron job will need this variable. Options:"
        echo "  1. Export it in your shell profile (~/.bashrc or ~/.zshrc)"
        echo "  2. Set it in the cron job (we'll add it if you provide it now)"
        echo ""
        read -rp "Enter ANTHROPIC_API_KEY (or press Enter to skip): " api_key
        if [[ -n "$api_key" ]]; then
            ANTHROPIC_API_KEY="$api_key"
        else
            echo ""
            echo "Proceeding without API key in cron. Make sure it's available"
            echo "in the cron environment (e.g., via ~/.bashrc)."
            echo ""
        fi
    fi
fi

# ============================================================================
# Mode selection
# ============================================================================

# Parse arguments — must happen before NON_INTERACTIVE is referenced
NON_INTERACTIVE=false
MODE="${FOXTRICH_HEARTBEAT_MODE:-session-only}"

for arg in "$@"; do
    case "$arg" in
        --non-interactive) NON_INTERACTIVE=true ;;
    esac
done

while [[ $# -gt 0 ]]; do
    case "$1" in
        --mode) MODE="$2"; shift 2 ;;
        --non-interactive) shift ;;  # already handled above
        --remove) MODE="--remove"; shift ;;
        session-only|breathing|full) MODE="$1"; shift ;;
        *) echo "Unknown argument: $1" >&2; exit 1 ;;
    esac
done

# Handle --remove
if [[ "$MODE" == "--remove" ]]; then
    echo "Removing Foxtrich heartbeat cron job..."
    crontab -l 2>/dev/null | grep -v "foxtrich.*heartbeat" | crontab - 2>/dev/null || true
    echo "Done. Heartbeat cron removed."
    exit 0
fi

# Validate mode
case "$MODE" in
    session-only|breathing|full)
        ;;
    *)
        echo "ERROR: Unknown mode '$MODE'. Use: session-only, breathing, or full" >&2
        exit 1
        ;;
esac

# ============================================================================
# Interval selection
# ============================================================================

case "$MODE" in
    session-only)
        CRON_SCHEDULE="*/30 * * * *"  # Every 30 minutes
        INTERVAL_DESC="every 30 minutes"
        ;;
    breathing)
        CRON_SCHEDULE="0 */2 * * *"  # Every 2 hours
        INTERVAL_DESC="every 2 hours"
        ;;
    full)
        CRON_SCHEDULE="0 */2 * * *"  # Every 2 hours
        INTERVAL_DESC="every 2 hours"
        ;;
esac

# ============================================================================
# Build cron line
# ============================================================================

# Environment variables the cron job needs
ENV_VARS="FOXTRICH_HOME=${FOXTRICH_HOME} FOXTRICH_HEARTBEAT_MODE=${MODE}"

if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then
    ENV_VARS="${ENV_VARS} ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}"
fi

if [[ -n "${FOXTRICH_BUDGET_LIMIT:-}" ]]; then
    ENV_VARS="${ENV_VARS} FOXTRICH_BUDGET_LIMIT=${FOXTRICH_BUDGET_LIMIT}"
fi

# Ensure PATH includes common locations for the claude CLI
PATH_LINE="PATH=/usr/local/bin:/usr/bin:/bin:${HOME}/.local/bin:${HOME}/.npm-global/bin"

CRON_LINE="${CRON_SCHEDULE} ${ENV_VARS} ${PATH_LINE} /usr/bin/python3 ${HEARTBEAT_PY} run ${MODE} >> ${FOXTRICH_HOME}/heartbeat/heartbeat-cron.log 2>&1"

# ============================================================================
# Preview and confirm
# ============================================================================

echo "=== Foxtrich Heartbeat Cron Installation ==="
echo ""
echo "Mode:       ${MODE}"
echo "Interval:   ${INTERVAL_DESC}"
echo "Script:     ${HEARTBEAT_PY}"
echo "Home:       ${FOXTRICH_HOME}"
echo "API key:    ${ANTHROPIC_API_KEY:+set (${#ANTHROPIC_API_KEY} chars)}${ANTHROPIC_API_KEY:-NOT SET}"
echo "Budget:     ${FOXTRICH_BUDGET_LIMIT:-no limit}"
echo ""
# Show cron entry with API key masked
DISPLAY_LINE="${CRON_LINE}"
if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then
    DISPLAY_LINE="${DISPLAY_LINE//$ANTHROPIC_API_KEY/sk-ant-***masked***}"
fi
echo "Cron entry:"
echo "  ${DISPLAY_LINE}"
echo ""

if [[ "$NON_INTERACTIVE" == "true" ]]; then
    echo "Non-interactive mode — installing automatically."
else
    read -rp "Install this cron job? [y/N] " confirm
    if [[ "$confirm" != [yY]* ]]; then
        echo "Aborted."
        exit 0
    fi
fi

# ============================================================================
# Install
# ============================================================================

# Remove any existing foxtrich heartbeat cron line, then add the new one
(
    crontab -l 2>/dev/null | grep -v "foxtrich.*heartbeat" || true
    echo "${CRON_LINE}"
) | crontab -

echo ""
echo "Installed. Verify with: crontab -l"
echo ""
echo "Useful commands:"
echo "  python3 ${HEARTBEAT_PY} status              # Check heartbeat state"
echo "  python3 ${HEARTBEAT_PY} test ${MODE}         # Dry run"
echo "  python3 ${HEARTBEAT_PY} run ${MODE}          # Manual trigger"
echo "  tail -f ${FOXTRICH_HOME}/heartbeat/heartbeat.log  # Watch logs"
echo "  bash ${SCRIPT_DIR}/install-cron.sh --remove  # Uninstall"
echo ""
