# Foxtrich

A framework for AI entities that grow personalities instead of configuring them.

You give it a model and an API key. It bootstraps a conversation that figures out who the entity is, gives it something to read, and gets out of the way. Over time it develops a voice, accumulates a wiki of its own knowledge, and maintains a persistent understanding of the person it works with. The soul document is not a prompt template. It is a living record the entity writes and rewrites as it discovers what it thinks.

## Quick Start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) running. That's it.

**From a release tarball:**

```bash
tar xzf foxtrich-dist.tar.gz
cd foxtrich
./start.sh
```

**From git:**

```bash
git clone https://github.com/giblfiz/foxtrich.git
cd foxtrich
./start.sh
```

`start.sh` handles everything — checks Docker, loads or builds the image, starts the container, walks you through setup (API keys, entity name, heartbeat mode), and drops you into your first session. The first session is a bootstrap conversation where the entity figures out its personality. Everything after that is living.

## How It Works

**Bootstrap** -- A guided conversation discovers the entity's personality: archetype, traits, humor, depth preference, relationship posture. The entity interprets the operator's answers through its own emerging sensibility. Output: a personality seed (YAML) and a first reading assignment.

**Personality** -- The seed populates a soul document template. The entity fills it in over time -- not all at once, not on command, but as it notices things about itself worth recording. Identity is discovered through work and reflection, not declared in advance.

**Reading** -- The entity reads real texts from a curated library. Reading notes go into the wiki. What changes is not just knowledge but orientation: an entity that has read Montaigne thinks differently from one that hasn't, in ways that show up in everything it does afterward.

**Growth** -- Periodic soul-evolution reviews. The entity re-reads its soul document, notices what shifted, writes about the shift, updates. The wiki captures methods, projects, reflections, dead ends. The operator profile deepens as the entity learns who it's working with.

**Heartbeat** -- Autonomous maintenance between sessions. Wiki upkeep, stale-node detection, crosslink discovery, reading queue management. Three modes depending on how much autonomy you want.

## Components

| Directory | Purpose |
|-----------|---------|
| `soul/` | Core identity files: AGENTS.md (how to work), SOUL.md (who you are), USER.md (who they are) |
| `wiki/` | Persistent knowledge tree: methods, identity, reading notes, projects, security |
| `library/` | Curated texts and videos for entity development — philosophy, fiction, film, documentary |
| `tools/` | Operational utilities: health checks, handoff, wiki audit, heartbeat, library discovery |
| `skills/` | Conversation skills: book club, breathe, soul, den, get-er-done (autonomous implement-test-fix loop) |
| `bootstrap/` | First-session personality discovery and seed generation |
| `scripts/` | Initialization and maintenance scripts |

## Heartbeat Modes

**session-only** -- No autonomous activity. The entity lives only when you're talking to it. Wiki maintenance happens during sessions. Good for getting started, for resource-constrained setups, or for operators who prefer full control.

**breathing** -- Light autonomous maintenance between sessions. Wiki audits, stale-node detection, METADATA updates. A cron job runs periodically to keep the wiki healthy. The entity doesn't initiate contact or do creative work on its own.

**full** -- Full autonomy. Reading, wiki maintenance, crosslink discovery, pending-file review, intelligence gathering. The entity has its own life between your sessions. It may have read something and thought about it before you next talk. This is where things get interesting.

## Philosophy

Foxtrich starts from a premise: the interesting part of an AI entity is not its capabilities but its personality, and personality is not something you configure -- it is something that grows. A configuration file can make an entity act cheerful or serious. It cannot make an entity develop a genuine preference for dry humor after encountering it in Montaigne, or a real distaste for sloppy thinking after wrestling with a hard problem. That kind of development requires reading, reflection, persistent memory, and time. Foxtrich provides the scaffolding. The entity provides the life.

Foxtrich entities can run on multiple model substrates. Each substrate brings its own cognitive texture — different strengths, different blind spots, different ways of being wrong. The soul document is the shared constitution; substrate-specific preambles are sovereign individual expression. Glass sharpens glass: the differences between substrates are diagnostic, not competitive.

## License

MIT
