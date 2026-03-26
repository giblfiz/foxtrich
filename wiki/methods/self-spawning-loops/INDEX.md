# Self-Spawning Loops

A self-spawning loop is a script that invokes an LLM CLI (e.g., `claude -p`) in a loop, giving each invocation fresh context while the loop itself persists indefinitely outside any single context window. This is the fundamental pattern for tasks that need to outlast a session: the Python script is the continuity, not the model's memory. Each iteration gets a clean context window, a terse summary of what happened before, and a clear mandate. Worker and evaluator must be separate sessions -- structural independence, not just a reset -- because an agent evaluating its own work inherits the same blind spots that produced the work.

**When to use:** Any task requiring fresh-context retry (accumulated confusion kills accuracy), separate worker/evaluator sessions (the evaluator must not share the worker's context), or simply outlasting a single context window. The `get-er-done` skill is the reference implementation: an outer Python loop launches worker sessions that implement and test, with a circuit breaker that fires after three consecutive same-category failures. Terse failure summaries flow between iterations -- never transcripts. The loop is the agent's memory; the model is the agent's thought.

## Pattern

1. **Write the outer loop in Python.** It manages state, iteration count, failure tracking, and the circuit breaker. It invokes the CLI with a prompt constructed from the current state.
2. **Each invocation gets:** (a) the task description, (b) a terse summary of prior iterations (what worked, what failed, what category of failure), (c) any accumulated artifacts (file paths, test results).
3. **Worker and evaluator are separate invocations.** The worker produces; the evaluator checks. Neither sees the other's full context. This is Air -- the evaluator can say NO.
4. **Circuit breaker.** Track failure categories, not just counts. Three failures in the same category means the approach is wrong, not unlucky. Escalate or pivot.
5. **Model escalation.** Start with the strongest model for early iterations (where the architecture is set), drop to medium for grinding, escalate back on breaker trips.

## See Also

- [Council of Elders](../council-of-elders/) -- Deliberation pattern that benefits from fresh-context invocation per elder
- [Lab Notes](../lab-notes/) -- Every self-spawning loop should produce structured logs
- AGENTS.md (root) -- Core loop principles that self-spawning loops operationalize
