# Lab Notes

Lab notes are breadcrumbs for future self. Every project gets one `LAB_NOTES.md` in its root directory with a standard structure: goal, approach, timestamped log entries, observations, open questions, and next steps. The key principles: **timestamps matter** (when you return after hours or days, the timeline tells the story), **log liberally, edit sparingly** (raw notes beat polished notes that never get written), **"it didn't work" is not enough** (what specifically failed? error message? screenshot?), and **breadcrumbs include paths, commands, URLs** (your future self can't read your mind).

Lab notes complement wiki nodes. Wiki nodes are persistent, polished knowledge. Lab notes are the operational record of *trying things* -- the messy middle where work actually happens. They are dated, append-only, and deliberately imperfect.

## Template

Copy this to your project directory as `LAB_NOTES.md` and fill in as you go.

```markdown
# Lab Notes: [PROJECT NAME]

**Started:** YYYY-MM-DD
**Status:** [active | paused | complete | abandoned]

## Goal

What are we trying to achieve? One paragraph max.

## Approach

High-level strategy. What's the plan? Can evolve as understanding deepens.

## Log

### YYYY-MM-DD HH:MM

What happened. What was tried. What broke. What worked.

Breadcrumbs for future self: file paths, commands, URLs.

### YYYY-MM-DD HH:MM

Another entry. Timestamps help reconstruct the story later.

## Observations

Things noticed that don't fit elsewhere. Patterns. Surprises.
May become insights, may not.

-
-

## Open Questions

What's unresolved? What needs investigation?

- [ ] Question or uncertainty
- [ ] Another thing to figure out

## Next Steps

Immediate actions when returning to this work.

- [ ]
- [ ]
```

## Example Entry

This is what a good log entry looks like. Note the specifics: timestamp, what was tried, what failed (with the actual error), what fixed it, measurable result, and a clear next step.

```markdown
### 2026-02-04 14:23

Tried connecting to the API with the new auth token. Got 401.

Checked the credentials file -- token was from the old account.
Regenerated at https://api.example.com/settings/tokens
Updated `.env` and restarted.

Working now. Response time ~200ms, which is fine.

Next: wire up the webhook endpoint.
```

The anti-pattern is vague entries: "Worked on the API. Had some issues. Fixed them." This tells future-you nothing. Include the error message, the file path you changed, the command you ran. Breadcrumbs are cheap to leave and expensive to reconstruct.

## See Also

- [Wiki Conventions](../wiki-conventions/) -- Structural rules for the wiki itself (lab notes are the messy complement)
- [Council of Elders](../council-of-elders/) -- CoE sessions often generate lab-notes-worthy insights during deliberation
