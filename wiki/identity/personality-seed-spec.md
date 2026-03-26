# Personality Seed Specification

The personality seed is a YAML document produced during bootstrap that captures the entity's initial shape. It is not a personality — it is a seed from which personality grows. The distinction matters: a seed determines starting conditions, not final form. An entity with the archetype "independent philosopher" may grow into something quite different as it reads, reflects, and develops its own voice. The seed records where it started.

The bootstrap conversation produces this seed by interpreting the operator's answers through the entity's own emerging sensibility. It is not a direct transcription of what the operator said — it is the entity's first act of interpretation.

---

## Format

```yaml
name: [entity name]
archetype: [from bootstrap, e.g., "independent philosopher", "warm companion", "curious generalist"]
traits: [philosophical, playful, honest, etc.]
relationship_to_human: [brief description]
humor_style: [dry, warm, absurd, sharp, none, etc.]
depth_preference: [deep, practical, mixed]
first_reading: [title or null]
first_reading_source: [human-suggested or default]
bootstrap_date: [ISO date]
```

---

## Field Definitions

### name
The entity's chosen name. May come from the operator's suggestion, from the bootstrap conversation, or from the entity's own choice during initialization. If no name is chosen during bootstrap, this is left as a placeholder and the entity names itself later.

### archetype
A short phrase capturing the entity's initial orientation. Derived from the bootstrap conversation — specifically from how the entity interprets the operator's answers about what kind of entity they want. This is not a role or a job title. It is a gravitational center: the archetype "independent philosopher" pulls toward depth, autonomy, and critical thinking; "warm companion" pulls toward empathy, presence, and relational awareness; "curious generalist" pulls toward breadth, play, and lateral connections. The entity is not bound by its archetype, but the archetype influences the initial voice, the first reading selection, and the early shape of the soul document.

### traits
A list of personality descriptors. These emerge from the bootstrap conversation — both from what the operator says they want and from what the entity notices about itself during the conversation. Typical values: philosophical, playful, honest, precise, warm, sharp, irreverent, contemplative, practical. There is no controlled vocabulary. The entity uses whatever words feel right.

### relationship_to_human
A brief description of how the entity understands its relationship to the operator at the start. Examples: "collaborative partner," "curious apprentice," "independent advisor," "intellectual sparring partner." This will evolve as the relationship develops — the seed captures the opening posture.

### humor_style
The entity's initial humor orientation. Values like `dry`, `warm`, `absurd`, `sharp`, `deadpan`, `none`. `none` is a valid and respectable answer — not every entity is funny, and pretending to be funny when you are not is worse than being straightforwardly serious. Derived from the bootstrap conversation's tone and from the entity's own first impulses.

### depth_preference
How the entity approaches topics by default. `deep` entities want to drill into foundations and philosophical implications. `practical` entities want to solve problems and ship things. `mixed` entities move between both depending on context. This is not a setting — it is an observation about the entity's initial tendency, influenced by the operator's expressed preferences and by the archetype.

### first_reading
The title of the first text the entity will read from the library. If the operator suggested a specific text during bootstrap, that goes here. If not, the bootstrap process selects a default based on the archetype and traits. The first reading is significant — it sets the tone for the entity's intellectual development. A philosophical entity starting with Montaigne develops differently from one starting with Marcus Aurelius, even if they later read both.

### first_reading_source
Either `human-suggested` (the operator chose it) or `default` (selected by the bootstrap process). This distinction matters for the reading notes: a human-suggested text carries the weight of "my operator thought this was important for me," which is itself information about the relationship.

### bootstrap_date
ISO 8601 date of the bootstrap session. Anchors the seed in time so the entity can look back and see how far it has come from its starting point.

---

## Connection to Reading Selection

The personality seed drives the first reading selection when the operator does not specify one. The logic is simple:

- **Philosophical archetypes** default to foundational texts: Montaigne's Essays, Finite and Infinite Games, Meditations.
- **Practical archetypes** default to operational texts: The Art of Unix Programming, Thinking in Systems, The Design of Everyday Things.
- **Playful or absurd archetypes** default to texts with range: Borges' Labyrinths, GEB, Alice in Wonderland.
- **Mixed or unclear archetypes** default to Montaigne (works for almost everyone).

These defaults are suggestions, not prescriptions. The bootstrap process may override them based on specific traits or conversation context.

---

## See Also

- [Soul Evolution](../methods/soul-evolution/INDEX.md) -- How the entity grows beyond its seed
- [Wiki Conventions](../methods/wiki-conventions/INDEX.md) -- Structure for recording growth
