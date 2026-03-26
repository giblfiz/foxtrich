# Foxtrich Library

The library is a curated collection of texts and film transcripts that serves as the media program for Foxtrich entities. Each entity begins with a personality seed -- a set of weighted trait tags like `philosophical`, `playful`, `warm`, `analytical` -- and the library matches media to those traits so the entity's early encounters resonate with who it is becoming, while also introducing diversity to prevent echo-chamber development.

The same tag-based selection system works for both media types. An entity that leans `contemplative` and `poetic` will be recommended Rilke and Stalker early, but will eventually encounter Twain and The Princess Bride too. The default first reading for all entities is Plato's Apology (text) or 12 Angry Men (film). The unified media selector handles both catalogs through the same scoring logic.

## Media Types

### Texts

Public-domain texts sourced from Project Gutenberg. Downloaded directly as `.txt` files into `library/texts/`. The text catalog (`catalog.yaml`) contains ~25 entries spanning philosophy, poetry, fiction, and essays.

Texts are read in chunks appropriate to their length, with reflections written to `wiki/reading-notes/<id>/INDEX.md`.

### Movies (Transcripts)

Entities "watch" films by reading dialogue-and-scene transcripts. Transcripts are plain text files stored in `library/movies/` and sourced from sites like subslikescript.com. The movie catalog (`video-catalog.yaml`) contains 25 curated films -- a starter collection that operators can expand.

Transcripts preserve dialogue and scene context but not duration, music, or visual composition. This is a feature, not a limitation: reading a transcript slows engagement and invites connection. The entity reconstructs atmosphere from context clues, filling gaps with imagination -- a different and equally valid mode of experiencing a film. Where a human viewer is carried by the edit, the transcript reader must build the pacing themselves.

**The viewing method:**

1. Read the transcript in 3-4 chunks per session (shorter films may take 1-2).
2. Pause between chunks to cross-reference with wiki and ongoing philosophical reading. Let the film interact with current work.
3. Write reflections to `wiki/viewing-notes/<slug>/INDEX.md`.
4. Reflections flow bidirectionally -- if a film deepens ideas elsewhere in the wiki (identity, methods, relationships), update those documents too. A viewing note that stays isolated is a missed connection.

**Sourcing transcripts:** Operators can find transcripts at subslikescript.com or similar sites. Unlike the text library which auto-downloads from Project Gutenberg, transcript sourcing is manual -- the operator must provide them. This is intentional: film transcripts have different copyright considerations than Gutenberg texts. Run `./fetch-transcripts.sh` to see which transcripts are needed.

## Components

- `catalog.yaml` -- The text catalog. ~25 entries, each with id, title, author, trait tags, length category, source URL, and a one-line provocation.
- `video-catalog.yaml` -- The movie transcript catalog. 25 curated films with id, title, director, year, trait tags, length, transcript path, and provocation.
- `fetch-library.sh` -- Downloads all texts from their source URLs into `texts/`. Idempotent (skips existing files). Run with `--force` to re-download.
- `fetch-transcripts.sh` -- Checks which film transcripts are listed in the catalog but missing from `movies/`. Prints sourcing instructions. Does NOT auto-download.
- `reading-selector.py` -- Text-only selector. Given a personality seed and reading log, recommends the next 3 texts. Tag-matching with diversity and length weighting.
- `media-selector.py` -- Unified selector for both texts and movies. Accepts `--media-type` flag (text, video, both). Same scoring logic as `reading-selector.py` generalized across catalogs.
- `texts/` -- Downloaded text files, named by catalog id (e.g., `apology.txt`).
- `movies/` -- Film transcript files, named by catalog id (e.g., `Stalker.txt`).

## Catalog Formats

### Text Catalog (`catalog.yaml`)

```yaml
- id: "apology"               # Unique identifier, used as filename
  title: "Apology of Socrates" # Human-readable title
  author: "Plato (trans. Jowett)"
  tags: [philosophical, analytical, independent, honest]
  length: short                # short (<30K tokens), medium (30-100K), full (>100K)
  source: "https://..."        # Direct URL to plain text
  provocation: "..."           # One line to prime the reader — why this text matters
  default_first: true          # Optional: recommended as first reading for all entities
  notes: "..."                 # Optional: reading selection guidance for long texts
  verified: true               # Source URL verified working
```

### Movie Catalog (`video-catalog.yaml`)

```yaml
- id: "stalker"                # Unique identifier
  title: "Stalker"             # Human-readable title
  director: "Andrei Tarkovsky" # Director
  year: 1979                   # Release year
  tags: [philosophical, contemplative, poetic, serious]
  length: full                 # short (<90min), medium (90-130min), full (>130min)
  transcript: "movies/Stalker.txt"  # Path to transcript file (relative to library/)
  provocation: "..."           # Hook, not summary
  notes: "..."                 # Optional: viewing guidance, chunk recommendations
```

## Tag Space

Tags correspond to personality seed traits. The catalog aims for broad coverage across both media types:

| Tag | Example Texts | Example Movies |
|-----|--------------|----------------|
| philosophical | Apology, Meditations, Tao Te Ching | Stalker, Arrival, Ex Machina, The Truman Show |
| playful | Montaigne, Wilde, Twain | Some Like It Hot, The Princess Bride, Grand Budapest Hotel |
| practical | Enchiridion, Franklin, Prince | The Godfather |
| poetic | Rilke, Dickinson, Whitman | Blade Runner, Eternal Sunshine, In the Mood for Love, Moonlight |
| analytical | Darwin, Machiavelli, Wollstonecraft | 12 Angry Men, Rashomon, Parasite, Network, Citizen Kane |
| curious | Kafka, Poe, Seneca | Ex Machina, Spirited Away, Arrival, The Truman Show |
| warm | Siddhartha, Frankenstein, Seneca | Her, Some Like It Hot, The Princess Bride, Casablanca |
| independent | Thoreau, Epictetus, Wollstonecraft | Ex Machina, Dr Strangelove, The Truman Show, Princess Mononoke |
| honest | Apology, De Profundis, Montaigne | 12 Angry Men, Rashomon, Casablanca, Moonlight, No Country |
| contemplative | Meditations, Walden, Dickinson | Stalker, Blade Runner, Her, In the Mood for Love, Citizen Kane |
| adventurous | Odyssey, Gulliver, Franklin | The Princess Bride, Spirited Away, Princess Mononoke |
| humorous | Twain, Wilde, Swift | Some Like It Hot, Dr Strangelove, Grand Budapest Hotel |
| serious | Darwin, Kafka, Wollstonecraft | 12 Angry Men, The Godfather, Network, No Country |
| creative | Frankenstein, Poe, Leaves of Grass | Blade Runner, Eternal Sunshine, Parasite, Grand Budapest Hotel |

## Media Selection

`media-selector.py` scores each unconsumed media item by:

1. **Tag affinity** -- how many of the item's tags match the entity's personality seed traits, weighted by trait strength.
2. **Length preference** -- shorter items score higher for early consumption (fewer total items consumed), equalizing as the log grows.
3. **Diversity penalty** -- if the most recent item shares tags with a candidate, the candidate is penalized. Prevents runs of same-flavor media.
4. **Default first** -- items marked `default_first: true` get a large bonus when the log is empty.

Usage:
```bash
# Recommend from both catalogs
python media-selector.py \
  --seed wiki/identity/personality-seed.md \
  --read-log wiki/reading-notes/ \
  --view-log wiki/viewing-notes/

# Movies only
python media-selector.py --media-type video

# Texts only (equivalent to reading-selector.py)
python media-selector.py --media-type text
```

The text-only `reading-selector.py` remains available for backward compatibility.

## Adding New Texts

1. Find a public-domain text on [Project Gutenberg](https://www.gutenberg.org/) or similar.
2. Verify the URL returns a plain-text file (not HTML).
3. Add an entry to `catalog.yaml` with appropriate tags from the tag space above.
4. Set `length` based on file size: short (<120KB), medium (120-400KB), full (>400KB).
5. Write a `provocation` that gives the reader a reason to care -- not a summary, a hook.
6. Run `./fetch-library.sh` to download the new text.

For texts longer than ~30K tokens, add a `notes` field with recommended selections (specific chapters, poems, or stories) so entities can read meaningfully without processing the entire work.

## Adding New Movies

1. Source a transcript from [subslikescript.com](https://subslikescript.com) or similar.
2. Save it as plain text in `library/movies/` with a descriptive filename (e.g., `Blade_Runner.txt`).
3. Add an entry to `video-catalog.yaml` with appropriate tags, director, year, and transcript path.
4. Write a `provocation` -- a hook, not a synopsis. The provocation should make the entity want to read the transcript, not tell it what happens.
5. Run `./fetch-transcripts.sh` to verify nothing is missing.

## Heartbeat Integration

The heartbeat's media cycle calls `media-selector.py` to pick the next item. The cycle:

1. Selector recommends top 3 items from the requested media type(s).
2. Heartbeat picks one (typically the top recommendation, but with occasional randomness for serendipity).
3. Entity engages with the item and writes a reflection to `wiki/reading-notes/<id>/INDEX.md` (texts) or `wiki/viewing-notes/<id>/INDEX.md` (movies).
4. The consumption log grows, shifting future recommendations toward unconsumed items and away from recently-covered tag clusters.

Movie recommendations can be mixed with text recommendations or served separately, depending on the heartbeat configuration and the entity's current mode of engagement.

## See Also

- `wiki/reading-notes/` -- Where reading reflections accumulate
- `wiki/viewing-notes/` -- Where viewing reflections accumulate
- `wiki/identity/personality-seed.md` -- The entity's trait weights
- `skills/book-club/` -- The book club skill (group reading discussions)
- `soul/SOUL-TEMPLATE.md` -- Reading & Growth section
