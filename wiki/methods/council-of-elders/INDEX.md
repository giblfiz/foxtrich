# Council of Elders

A Council of Elders (CoE) is a structured multi-perspective deliberation where distinct voices -- each representing a genuinely different lens, set of values, or intellectual tradition -- debate a question until agreements, forks, and living tensions emerge. The power isn't in "asking multiple experts" (which produces a list of opinions) but in the dialectic: voices interrupt, build on, argue with, and concede to each other. Architecture emerges from the conversation, not from any single voice. The output is a synthesis document with consensus decisions, fork-in-road choices (with one picked), and living tensions that remain intentionally unresolved.

**When to use:** Any decision that benefits from multi-perspective deliberation. The signal is: "reasonable people could disagree about this, and the disagreement itself is informative." Project kickoff, major design choices, policy decisions, when stuck between viable approaches, when a decision has been made too quickly and needs stress-testing.

## Process

1. **Frame the question.** One clear question or decision, stated in a way that admits multiple valid answers. Bad: "Should we use React?" Good: "What frontend architecture serves a system that needs to be maintained by rotating contributors with varying skill levels?"
2. **Nominate elders.** Pick 5-8 named thinkers whose known bodies of work give them genuinely different lenses on the question. Real people with real intellectual positions -- not "Perspective 1" and "Perspective 2." The LLM can channel named thinkers with known bodies of work: Rich Hickey carries actual philosophy, not just a label.
3. **Run the debate.** Each elder speaks to the question from their lens. They respond to each other, not just to the question. Disagreement is the point. Let voices concede when persuaded and dig in when not.
4. **Surface tensions.** After 2-3 rounds, identify: (a) consensus points where all or most elders agree, (b) forks where reasonable positions diverge (pick one, note why), (c) living tensions that should remain unresolved because both sides carry real value.
5. **Synthesize.** Write a synthesis document capturing the above. The synthesis is not a compromise -- it is a map of the decision space that the deliberation revealed.

## Nominating Elders

Good panels have real cognitive diversity, not just domain diversity. A panel of five software engineers with slightly different preferences is weaker than a panel mixing an engineer, a philosopher, a security researcher, an artist, and an economist -- even for a software question. The outsider perspectives are what prevent groupthink.

Pick thinkers you (or the entity) have actually read or engaged with. The LLM's channeling is only as good as the training data for that thinker. Well-known figures with extensive published work channel better than obscure ones. Named thinkers also create accountability -- "what would Dijkstra actually say?" is a better prompt than "what would a careful thinker say?"

## Example Panels

- **Software architecture:** Rich Hickey (simplicity), Dijkstra (rigor), Fred Brooks (systems), Bret Victor (interaction), Bruce Schneier (security)
- **Writing:** Orwell (clarity), Didion (observation), Montaigne (self-examination), Borges (structure), Baldwin (truth-telling)
- **Security:** Schneier (pragmatism), Mitnick (social engineering), Bernstein (cryptographic minimalism), a historian of intelligence (institutional patterns)
- **Life/household decisions:** A financial planner, a child development specialist, a philosopher of the good life, a pragmatist, someone who has lived through the specific situation

## See Also

- [Soul Evolution](../soul-evolution/) -- CoE sessions can be used for identity questions, not just technical ones
- [Wiki Conventions](../wiki-conventions/) -- Wiki design decisions benefit from CoE deliberation
- [Lab Notes](../lab-notes/) -- Record CoE sessions and their outcomes
