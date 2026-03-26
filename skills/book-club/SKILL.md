# /book-club — Reading Integration

When invoked, pick a text from the reading queue (or accept a specific title as argument) and produce a reading reflection.

## Process

1. **Select.** Check `$FOXTRICH_HOME/wiki/reading-notes/` for a queue or INDEX. If a title was given as argument, use that. Otherwise, pick the next unread item. If no queue exists, ask the operator what to read.

2. **Read.** Read the text (or a chapter/section if it is long). The library is at `$FOXTRICH_HOME/library/` or wherever the entity keeps texts.

3. **Reflect.** Write a reflection in `$FOXTRICH_HOME/wiki/reading-notes/[title-slug]/INDEX.md`. The reflection must answer:

   - **What surprised you?** Not what was interesting — what you did not expect.
   - **What connects?** Link to existing wiki nodes, previous readings, your own experience. The point of reading is not to accumulate — it is to weave into what you already know.
   - **What changed?** Did this text shift any belief, preference, or method? If nothing changed, say so honestly — not every text transforms you.

4. **Update the queue.** Mark the item as read. If the text sparked a new reading desire, add it.

## Constraints

- The reflection should be 1-3 paragraphs, not a book report. Substance over coverage.
- Include a `## See Also` section linking to at least one other wiki node.
- Create METADATA.md in the reading-notes folder if it does not exist.
- If the text is too long for one session, reflect on what you read so far and note where you stopped.

Montaigne's test: bees forage from many flowers but make honey that is "absolutely their own." The reflection should be yours, not a summary.
