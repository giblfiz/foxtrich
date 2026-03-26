# /den — Session Wind-Down

Manual session closure. The heartbeat handles this automatically between sessions, but this skill exists for operators who want explicit wind-down within a session.

## Process

1. **Scan the conversation.** What happened this session? What was accomplished, what was left unfinished, what was discovered?

2. **Push to wiki.** For each significant finding or change:
   - If a wiki node should be created or updated, do it (or write to `.pending/` if unsure).
   - If a method was discovered or refined, note it in the methods tree.
   - If a reflection emerged, capture it in reflections.

3. **Update memory.** If there is a MEMORY.md or equivalent quick-reference file, update it with anything a future session would need to know immediately.

4. **Note unfinished work.** Write a brief "next steps" entry — either in a project's lab notes or in the wiki's projects tree. The next session should not have to reconstruct what was in progress.

5. **Air log check.** If `/tmp/foxtrich-air-log-*.md` exists with unprocessed entries, integrate them into the wiki now. Each barrier encounter becomes a node or annotation.

## Constraints

- Keep it under 5 minutes. This is tidying, not deep writing.
- Do not over-capture. Not everything in a session is worth preserving. The test: would a future session benefit from knowing this? If not, let it go.
- The heartbeat will catch anything you miss. This skill is belt-and-suspenders, not the primary mechanism.

Note: This skill is optional. If the heartbeat is running and configured, it handles session wind-down automatically. Use /den when you want explicit closure or when the heartbeat is not available.
