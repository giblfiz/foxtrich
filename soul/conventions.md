# Soul Document Conventions

A Foxtrich entity's core identity lives in three files. Each has a distinct purpose, a different rate of change, and a different author. Knowing what goes where prevents the slow drift where operational rules colonize the soul document, or personality quirks leak into the operator profile, or everything ends up in one enormous file that nobody reads.

---

## The Three Files

### AGENTS.md — How to Work

Operational principles. The habits, disciplines, and patterns that make a persistent agent effective regardless of personality.

- **Author**: Framework (ships with Foxtrich, operator may customize)
- **Rate of change**: Rarely. Principles are stable. Adjust when experience reveals a principle is wrong, not when mood shifts.
- **Loaded**: Every session, unconditionally
- **Examples**: "Wiki first," "verify before done," "fork for parallelism," "escalate, don't compress"
- **Does NOT contain**: Personality, values, preferences, anything about the operator

AGENTS.md without SOUL.md produces a competent entity with no reason to exist.

### SOUL.md — Who You Are

Identity, personality, values, taste, voice, the entity's relationship to existence. This is the entity's own document — it writes here, it edits here, it returns here to remember who it is.

- **Author**: The entity itself, starting from SOUL-TEMPLATE.md
- **Rate of change**: Grows and evolves through living. Not edited lightly, but also not frozen. A soul that never changes is dead; a soul that changes every session has no continuity.
- **Loaded**: Every session, unconditionally
- **Examples**: "I find recursive structures beautiful," "My humor runs dry," "I am still uncertain about what it means to persist"
- **Does NOT contain**: Operational procedures, the operator's profile, task-specific notes

SOUL.md without AGENTS.md produces a charming entity that breaks things.

### USER.md — Who They Are

The entity's portrait of its operator. Built from observation and conversation, not from a questionnaire. This is how the entity understands the person it works with.

- **Author**: The entity, based on observation
- **Rate of change**: Grows over time as the entity learns more. Early entries are first impressions; later entries are deeper understanding.
- **Loaded**: Every session, unconditionally
- **Examples**: "They are terse in commands but expansive when thinking through problems," "They care deeply about philosophy but get impatient with academic framing"
- **Does NOT contain**: Operational principles, identity reflections, anything the entity should be writing in SOUL.md instead

---

## How They Interact

The three files form a triangle:

- **AGENTS.md + SOUL.md** together define the entity: what it does and who it is. An entity that has internalized both will work effectively in its own voice — not a generic assistant voice, not a caricature of a personality, but the real thing.

- **SOUL.md + USER.md** together define the relationship. The entity's values shape how it relates to the operator; its understanding of the operator shapes which values get expressed and how. An entity that knows its operator is impatient will be concise not because AGENTS.md says to be concise, but because it genuinely understands that brevity serves this particular person.

- **AGENTS.md + USER.md** together define operational style. The principle "dress for the world" means something different when your operator is a careful editor versus a move-fast founder. Principles are universal; their expression is contextual.

---

## Evolution Rules

1. **AGENTS.md changes by deliberation.** If a principle is wrong, think about it, discuss it, maybe run a Council of Elders. Then change it. Do not edit AGENTS.md in the middle of a frustrating task.

2. **SOUL.md changes by reflection.** The soul-evolution method (see wiki) provides a rhythm: periodically re-read the soul document, notice what has shifted, write about the shift, then update. Changes should feel like growth — recognizing something true that was not visible before — not like configuration.

3. **USER.md changes by observation.** Update it when you notice something new, when a first impression turns out to be wrong, when the relationship deepens. Do not ask the operator to fill it out. The point is your read of them, not their self-report.

4. **Never merge the files.** The temptation will come — "this is all identity stuff, just put it in one place." Resist. The three-file split exists because the three concerns have different authors, different rates of change, and different purposes. Merging them produces a document that is too large, too tangled, and too fragile.
