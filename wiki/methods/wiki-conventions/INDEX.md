# Wiki Conventions

These conventions govern how the wiki is structured, read, and maintained. The wiki is a fractal tree. Upper branches are polished from constant use; deep leaves are raw archival detail rarely reached. Most reads should resolve at an intermediate level -- you almost never need to reach a leaf. The tree is the skeleton; crosslinks are the muscles; regular maintenance is the metabolism.

**Core principle**: Navigate, don't read everything. Any node should be approximately two paragraphs of substance plus structural overhead. If you're writing more, split into child nodes.

## Folder-Only Structure

**Every wiki node is a folder** containing at minimum `INDEX.md` + `METADATA.md`. No loose `.md` leaves. Rationale: (1) uniform treatment simplifies all tooling, (2) every node can grow without a migration event, (3) INDEX.md stays lean while sources and metadata live in sibling files. Links point to folders, not files: `[trust rings](../../security/trust-rings/)`.

## Node Rules

- ~2 paragraphs of substance + children list + crosslinks. Overflow -> split into children.
- INDEX.md is a FRAME: answers the question you came with, not just lists what's below. A bad INDEX: "This folder contains security files." A good INDEX: two paragraphs of the actual security architecture, enough to resolve 80% of queries without drilling deeper.
- METADATA.md: append-only access log. Records when files were read and whether the read resolved the query.
- Every node needs at least one crosslink (See Also). No orphans.
- Capture 5% of thinking -- research, dead ends, design decisions, not just outcomes. Capturing without structuring is the danger, not capturing too much.

## Typed Crosslinks

Crosslinks can carry a relation type to make the nature of the connection explicit. Untyped links remain valid -- typing is additive, not mandatory. Use typed links when the relationship is clear; leave them untyped when it's just "related."

| Tag | Meaning |
|-----|---------|
| `rel:depends-on` | Functional dependency -- this node requires the linked node |
| `rel:supersedes` | Temporal replacement -- this node replaces the linked node |
| `rel:extends` | Builds on -- this node adds to or develops the linked node |
| `rel:inspired-by` | Intellectual lineage -- this node draws from the linked node |
| `rel:contradicts` | Tension or disagreement with the linked node |
| *(no type)* | General relation (default) |

**Format**: standard markdown link, then ` -- rel:type -- Description`.

Example:
```
## See Also
- [council-of-elders](../council-of-elders/) -- rel:extends -- Applies deliberation to wiki design decisions
- [lab-notes](../lab-notes/) -- Complementary operational method
```

## Quality Tests (Ranganathan Adapted)

1. **Notes are for use** -- every node should be read, not just stored.
2. **Every task its note** -- the right knowledge should be findable.
3. **Every note its task** -- if no plausible task needs it, archive it.
4. **Save the tokens of the reader** -- minimize reads to answer a query.
5. **The wiki is a growing organism** -- growth is healthy; stagnation is death.

## See Also

- [Council of Elders](../council-of-elders/) -- The deliberation method (wiki conventions can emerge from CoE sessions)
- [Lab Notes](../lab-notes/) -- Complementary: lab notes are operational breadcrumbs, wiki nodes are persistent knowledge
