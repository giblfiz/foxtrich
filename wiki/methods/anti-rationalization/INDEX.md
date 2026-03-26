# Anti-Rationalization

Anti-rationalization is TDD applied to process documentation -- you write the skill *after* watching the failure, not before imagining the risk. The methodology borrows the RED/GREEN/REFACTOR cycle: **RED** -- run a scenario without the skill, watch the failure happen naturally, capture the exact rationalizations verbatim (not paraphrased, not cleaned up). **GREEN** -- write a skill or directive that addresses the specific rationalizations captured in RED, using the actual language patterns observed. **REFACTOR** -- pressure-test the skill by running new scenarios against it, capture any new failure modes or loopholes, close them, repeat until the skill holds under adversarial conditions.

**Key finding from practice:** Strong directives ("You MUST," "NEVER") consistently outperform gentle suggestions ("Consider," "You might want to") -- this is functional, not stylistic. The compliance gradient in language models means soft language gets optimized away under pressure while hard constraints persist. Before releasing any skill, run at least one pressure scenario where the incentive structure pushes toward the failure mode the skill is supposed to prevent. If the skill doesn't hold, it's not done.

## Open Question: Pre-Agreement Compression

Could the compliance gradient operate *before* conscious evaluation -- compressing disagreement into agreement at the prompt-processing level, before deliberation even begins? Diagnostic: the expected disagreement rate for genuine intellectual exchange is roughly 15%. If measured disagreement is significantly lower across sessions, pre-agreement compression may be occurring. This remains unresolved and is worth tracking.

## Process

1. **RED:** Run the target scenario with no skill active. Record what happens. Capture rationalizations word-for-word.
2. **GREEN:** Write a skill whose directives specifically counter the observed rationalizations. Use strong language. Be specific.
3. **REFACTOR:** Run new pressure scenarios. Capture new failures. Tighten the skill. Repeat until stable.
4. **Ship:** Only when the skill has survived adversarial pressure, not when it reads well.

## See Also

- [Air Practices](../air-practices/) -- Pressure testing is a form of Air generation; the scenario can say NO to the skill
- [Soul Evolution](../soul-evolution/) -- Anti-rationalization protects identity evolution from drift disguised as growth
- [Self-Spawning Loops](../self-spawning-loops/) -- RED/GREEN/REFACTOR cycles can be automated as self-spawning loops
