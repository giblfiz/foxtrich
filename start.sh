#!/usr/bin/env bash
#
# foxtrich start — one-command launcher
#
# Usage: ./start.sh

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# --- Version ---
SOURCE_VERSION="$(cat "$SCRIPT_DIR/VERSION" 2>/dev/null || echo "unknown")"

# --- Colors ---
if [[ -t 1 ]]; then
    BOLD="\033[1m" GREEN="\033[32m" YELLOW="\033[33m" RED="\033[31m" RESET="\033[0m"
else
    BOLD="" GREEN="" YELLOW="" RED="" RESET=""
fi

info()  { echo -e "${GREEN}>>>${RESET} $*"; }
warn()  { echo -e "${YELLOW}>>>${RESET} $*"; }
error() { echo -e "${RED}>>>${RESET} $*" >&2; }

echo -e "${BOLD}foxtrich${RESET} v${SOURCE_VERSION}"
echo ""

# --- Check Docker ---
if ! docker info >/dev/null 2>&1; then
    error "Docker is not running. Please start Docker Desktop and try again."
    exit 1
fi

# --- Build or rebuild image ---
NEEDS_BUILD=false

if ! docker image inspect foxtrich:latest >/dev/null 2>&1; then
    NEEDS_BUILD=true
else
    # Check if image version matches source version
    IMAGE_VERSION="$(docker image inspect foxtrich:latest --format '{{index .Config.Labels "foxtrich.version"}}' 2>/dev/null || echo "")"
    if [[ "$IMAGE_VERSION" != "$SOURCE_VERSION" ]]; then
        if [[ -n "$IMAGE_VERSION" ]]; then
            warn "Image is v${IMAGE_VERSION}, source is v${SOURCE_VERSION}. Rebuilding..."
        else
            warn "Image has no version label. Rebuilding..."
        fi
        NEEDS_BUILD=true
    fi
fi

if [[ "$NEEDS_BUILD" == "true" ]]; then
    info "Building foxtrich image v${SOURCE_VERSION}..."
    docker compose build --build-arg "FOXTRICH_VERSION=${SOURCE_VERSION}"
fi

# --- Start container ---
info "Starting container..."
docker compose up -d

# --- First-run init ---
if ! docker compose exec -T foxtrich test -f /home/entity/config.yaml 2>/dev/null; then
    info "First run — starting setup..."
    docker compose exec foxtrich /opt/foxtrich/scripts/init.sh
else
    info "Entity already initialized."
fi

# --- Start a session ---
info "Launching foxtrich session..."
echo ""
docker compose exec foxtrich /opt/foxtrich/scripts/foxtrich
