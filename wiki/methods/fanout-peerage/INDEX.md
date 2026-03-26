# Fanout Peerage

Fanout peerage is hierarchical parallelization with ranked roles that map cognitive tiers to agent responsibilities. Five ranks: **Duke** (session-level, silent orchestrator -- holds the full picture, never does leaf work), **Count** (decomposition -- breaks work into domains, defines interface contracts between domains, writes the manifest), **Baron** (domain execution -- owns a coherent chunk, manages its own Knights), **Knight** (leaf-node tasks -- single focused unit of work, reports HIT/MISS), **Scout** (reconnaissance and search -- lightweight, expendable, returns raw findings without judgment). The hierarchy is not bureaucracy; it is cognitive architecture. The Duke's context window holds the shape of the whole; the Knight's holds the shape of one task. Neither can do the other's job well.

**When to use:** Any task large enough that a single agent's context window cannot hold both the architecture and the details. The signal is: you find yourself doing leaf-node work and losing track of the overall structure. The Count's job is the critical leverage point -- good decomposition into domains with clean interface contracts makes everything downstream tractable. Bad decomposition (overlapping domains, unclear contracts) cascades into confusion at every rank. Coordination happens through append-only logs and the interface contracts defined upfront by the Count, not through shared mutable state. Bounded failure: if a Baron's domain fails, it fails cleanly without poisoning adjacent domains.

## Rank-to-Model Mapping

| Rank | Cognitive tier | Typical model |
|------|---------------|---------------|
| Duke | Heavyweight | Opus-class |
| Count | Heavyweight | Opus-class |
| Baron | Medium | Sonnet-class |
| Knight | Medium/Light | Sonnet or Haiku |
| Scout | Lightweight | Haiku-class |

**Default tier is Sonnet.** Most work (Baron, Knight) runs on Sonnet to keep costs responsible. Opus is reserved for escalation: circuit breaker events, complex architectural deliberation (Duke/Count), or when the operator explicitly requests it. Haiku handles lightweight recon (Scout). The operator pays their own API bill -- defaults should reflect that.

## See Also

- [Self-Spawning Loops](../self-spawning-loops/) -- Peerage ranks can be implemented as self-spawning loops for persistence
- [Council of Elders](../council-of-elders/) -- Deliberation complements parallelization; use CoE for the Count's decomposition decisions
- [Lab Notes](../lab-notes/) -- Each Baron should maintain domain-level lab notes
