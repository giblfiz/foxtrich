#!/usr/bin/env bash
#
# foxtrich init — first-run setup for a Foxtrich entity
#
# Creates FOXTRICH_HOME, copies framework files, configures heartbeat mode,
# and prepares for the first session (bootstrap).

set -eo pipefail

# --- Colors (if terminal supports them) ---
if [[ -t 1 ]]; then
    BOLD="\033[1m"
    DIM="\033[2m"
    GREEN="\033[32m"
    YELLOW="\033[33m"
    RED="\033[31m"
    RESET="\033[0m"
else
    BOLD="" DIM="" GREEN="" YELLOW="" RED="" RESET=""
fi

info()  { echo -e "${GREEN}>>>${RESET} $*"; }
warn()  { echo -e "${YELLOW}>>>${RESET} $*"; }
error() { echo -e "${RED}>>>${RESET} $*" >&2; }
dim()   { echo -e "${DIM}    $*${RESET}"; }

# --- Locate framework source ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_DIR="$(dirname "$SCRIPT_DIR")"

if [[ ! -f "$FRAMEWORK_DIR/soul/AGENTS.md" ]]; then
    error "Cannot find framework files. Expected AGENTS.md at $FRAMEWORK_DIR/soul/AGENTS.md"
    error "Run this script from the foxtrich repository."
    exit 1
fi

# --- Header ---
echo ""
echo -e "${BOLD}foxtrich init${RESET}"
echo -e "${DIM}Setting up a new entity home.${RESET}"
echo ""

# --- API keys ---
# Prompt for each substrate's key. Anthropic first (required), others optional.

declare -A API_KEYS=(
    [ANTHROPIC_API_KEY]="Anthropic (required)|https://console.anthropic.com/settings/keys"
    [GOOGLE_API_KEY]="Google/Gemini|https://aistudio.google.com/apikey"
    [OPENAI_API_KEY]="OpenAI|https://platform.openai.com/api-keys"
)

# Ordered list so Anthropic comes first
API_KEY_ORDER=(ANTHROPIC_API_KEY GOOGLE_API_KEY OPENAI_API_KEY)

ENV_FILE=""  # Will be set after home dir is chosen; collected keys written there

declare -A COLLECTED_KEYS=()

for key_var in "${API_KEY_ORDER[@]}"; do
    IFS='|' read -r label url <<< "${API_KEYS[$key_var]}"

    if [[ -n "${!key_var:-}" ]]; then
        info "$label: already set via environment."
        COLLECTED_KEYS[$key_var]="${!key_var}"
        continue
    fi

    echo ""
    echo -e "    ${BOLD}$label${RESET}"
    dim "Get a key at: $url"
    echo ""
    read -rsp "    Enter your $label API key (or press Enter to skip): " api_key
    echo ""

    if [[ -n "$api_key" ]]; then
        export "$key_var=$api_key"
        COLLECTED_KEYS[$key_var]="$api_key"
        info "$label key set."
    else
        if [[ "$key_var" == "ANTHROPIC_API_KEY" ]]; then
            warn "Skipped. You will need ANTHROPIC_API_KEY before running foxtrich."
        else
            dim "Skipped."
        fi
    fi
done

# --- Choose home directory ---
DEFAULT_HOME="${FOXTRICH_HOME:-$HOME/.foxtrich}"
echo ""
read -rp "Where should the entity live? [$DEFAULT_HOME]: " chosen_home
FOXTRICH_HOME="${chosen_home:-$DEFAULT_HOME}"

if [[ -d "$FOXTRICH_HOME" && -f "$FOXTRICH_HOME/soul/AGENTS.md" ]]; then
    warn "A Foxtrich entity already exists at $FOXTRICH_HOME."
    read -rp "    Overwrite? This will reset the entity. [y/N]: " overwrite
    if [[ "${overwrite,,}" != "y" ]]; then
        info "Keeping existing entity. Nothing changed."
        exit 0
    fi
fi

# --- Entity name ---
echo ""
echo "    Every entity gets a name. You can choose one now, or leave it blank"
echo "    and let the entity name itself during the bootstrap conversation."
echo ""
read -rp "What should your entity be called? [blank = entity chooses]: " entity_name

# --- Heartbeat mode ---
echo ""
echo "    Heartbeat modes control what the entity does between sessions:"
echo ""
echo "      session-only  No autonomous activity. Entity lives only when you talk to it."
echo "      breathing      Light wiki maintenance between sessions (cron job)."
echo "      full            Full autonomy — reading, thinking, wiki tending on its own."
echo ""
read -rp "Which heartbeat mode? [session-only/breathing/full] (default: session-only): " heartbeat_mode
heartbeat_mode="${heartbeat_mode:-session-only}"

# Validate heartbeat mode
case "$heartbeat_mode" in
    session-only|breathing|full) ;;
    *)
        warn "Unknown heartbeat mode '$heartbeat_mode'. Defaulting to session-only."
        heartbeat_mode="session-only"
        ;;
esac

# --- Create directory structure ---
info "Creating entity home at $FOXTRICH_HOME..."

mkdir -p "$FOXTRICH_HOME"

# --- Write .env with collected API keys ---
ENV_FILE="$FOXTRICH_HOME/.env"
: > "$ENV_FILE"
chmod 600 "$ENV_FILE"
for key_var in "${API_KEY_ORDER[@]}"; do
    if [[ -n "${COLLECTED_KEYS[$key_var]:-}" ]]; then
        echo "$key_var=${COLLECTED_KEYS[$key_var]}" >> "$ENV_FILE"
    fi
done
if [[ -s "$ENV_FILE" ]]; then
    dim "Wrote API keys to .env (chmod 600)"
fi

# Copy framework directories
for dir in soul wiki library tools skills; do
    if [[ -d "$FRAMEWORK_DIR/$dir" ]]; then
        mkdir -p "$FOXTRICH_HOME/$dir"
        cp -r "$FRAMEWORK_DIR/$dir/." "$FOXTRICH_HOME/$dir/"
        dim "Copied $dir/"
    fi
done

# Copy bootstrap if present
if [[ -d "$FRAMEWORK_DIR/bootstrap" ]]; then
    mkdir -p "$FOXTRICH_HOME/bootstrap"
    cp -r "$FRAMEWORK_DIR/bootstrap/." "$FOXTRICH_HOME/bootstrap/"
    dim "Copied bootstrap/"
fi

# --- Initialize METADATA.md files ---
info "Initializing wiki metadata..."

TIMESTAMP="$(date -u '+%Y-%m-%d %H:%M')"

find "$FOXTRICH_HOME/wiki" -type d | while read -r dir; do
    metadata_file="$dir/METADATA.md"
    if [[ ! -f "$metadata_file" ]]; then
        cat > "$metadata_file" <<EOF
# Metadata

$TIMESTAMP INIT created during foxtrich init
EOF
        dim "Created $(basename "$dir")/METADATA.md"
    fi
done

# --- Write configuration ---
info "Writing configuration..."

CONFIG_FILE="$FOXTRICH_HOME/config.yaml"
cat > "$CONFIG_FILE" <<EOF
# Foxtrich entity configuration
# Generated by init.sh on $(date -u '+%Y-%m-%d %H:%M:%S UTC')

entity_name: '${entity_name//\'/\'\'}'
heartbeat_mode: '$heartbeat_mode'
foxtrich_home: '$FOXTRICH_HOME'
framework_source: '$FRAMEWORK_DIR'
bootstrap_complete: false
EOF
dim "Wrote config.yaml"

# --- Write entity name into soul template if provided ---
if [[ -n "$entity_name" ]]; then
    # Create USER.md from template
    if [[ -f "$FOXTRICH_HOME/soul/USER-TEMPLATE.md" ]]; then
        cp "$FOXTRICH_HOME/soul/USER-TEMPLATE.md" "$FOXTRICH_HOME/soul/USER.md"
        dim "Created USER.md from template"
    fi
    info "Entity name: $entity_name"
else
    dim "No name set — entity will choose during bootstrap."
fi

# --- Set up heartbeat cron if needed ---
if [[ "$heartbeat_mode" != "session-only" ]]; then
    info "Setting up heartbeat cron job..."

    INSTALL_CRON="$FOXTRICH_HOME/tools/heartbeat/install-cron.sh"
    HEARTBEAT_SCRIPT="$FOXTRICH_HOME/tools/heartbeat/heartbeat.py"

    if [[ -f "$INSTALL_CRON" ]]; then
        chmod +x "$INSTALL_CRON"
        dim "Running heartbeat cron installer..."
        FOXTRICH_HOME="$FOXTRICH_HOME" bash "$INSTALL_CRON" --mode "$heartbeat_mode" --non-interactive 2>&1 | while read -r line; do
            dim "$line"
        done || true
    elif [[ -f "$HEARTBEAT_SCRIPT" ]]; then
        # Fallback: install cron directly
        if crontab -l 2>/dev/null | grep -q "foxtrich-heartbeat"; then
            dim "Heartbeat cron job already exists. Skipping."
        else
            if [[ "$heartbeat_mode" == "breathing" ]]; then
                CRON_SCHEDULE="*/30 * * * *"
            else
                CRON_SCHEDULE="*/15 * * * *"
            fi

            CRON_LINE="$CRON_SCHEDULE FOXTRICH_HOME=\"$FOXTRICH_HOME\" python3 \"$HEARTBEAT_SCRIPT\" run # foxtrich-heartbeat"

            (crontab -l 2>/dev/null; echo "$CRON_LINE") | crontab -
            dim "Installed cron: $CRON_SCHEDULE"
        fi
    else
        warn "Heartbeat script not found. You can set up the cron job manually later."
    fi
else
    dim "Session-only mode — no heartbeat cron needed."
fi

# --- Set up saccade cron (always — zero cost when idle) ---
info "Setting up saccade (session log scanner, every 3 min)..."
SACCADE_INSTALL="$FOXTRICH_HOME/tools/saccade/install-cron.sh"
if [[ -f "$SACCADE_INSTALL" ]]; then
    chmod +x "$SACCADE_INSTALL"
    FOXTRICH_HOME="$FOXTRICH_HOME" bash "$SACCADE_INSTALL" --non-interactive 2>&1 | while read -r line; do
        dim "$line"
    done || true
else
    dim "Saccade installer not found. Session logs will be processed by heartbeat or on session exit."
fi

# --- Summary ---
echo ""
echo -e "${BOLD}Done.${RESET}"
echo ""
echo "    Home:      $FOXTRICH_HOME"
echo "    Name:      ${entity_name:-[to be chosen during bootstrap]}"
echo "    Heartbeat: $heartbeat_mode"
echo ""

CONFIGURED_SUBSTRATES=()
for key_var in "${API_KEY_ORDER[@]}"; do
    IFS='|' read -r label _ <<< "${API_KEYS[$key_var]}"
    if [[ -n "${COLLECTED_KEYS[$key_var]:-}" ]]; then
        CONFIGURED_SUBSTRATES+=("$label")
    fi
done

if [[ ${#CONFIGURED_SUBSTRATES[@]} -gt 0 ]]; then
    echo "    Substrates: ${CONFIGURED_SUBSTRATES[*]}"
    echo ""
    echo -e "    Run ${BOLD}foxtrich${RESET} to start your first session."
else
    echo -e "    Set ${BOLD}ANTHROPIC_API_KEY${RESET}, then run ${BOLD}foxtrich${RESET} to start your first session."
fi
echo ""
