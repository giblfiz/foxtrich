---
name: get-er-done
description: Autonomous implement-test-fix loop that keeps working until acceptance tests actually pass. Spawns an external Python loop that invokes separate worker and tester CLI sessions, escalating through unit tests, E2E, headless Playwright, headed screenshots, and multi-model vision analysis. Circuit breaker after repeated failures reframes the approach. The operator never needs to babysit.
---

# Get-Er-Done — Mechanical Verify-Before-Done

You are setting up an autonomous work loop. Your job is to help the operator define **what done looks like**, then launch a Python script that does the actual looping outside your context window.

## Why This Exists

The Core Loop says "Did it work? How would I know? Check. Fix. Repeat." But within a single session you have no enforcement mechanism — you can forget, get optimistic, mark-to-market. This skill makes the loop mechanical: a separate tester session checks the work, and the outer script literally cannot exit until tests pass (or the circuit breaker fires).

The key innovation: **the loop lives outside any single context window.** Each worker and tester invocation gets a fresh context. The worker cannot fool the tester. The tester cannot be swayed by sunk cost. Air is structural, not aspirational.

## Protocol

### Step 1: Define the Task Spec

Before launching, you MUST create a task spec file. Work with the operator to define:

```markdown
# Task Spec — [title]

## Objective
[What needs to be built/fixed/changed]

## Working Directory
[Where the code lives — absolute path]

## Acceptance Criteria
[Numbered list of concrete, testable criteria]
1. ...
2. ...

## Test Levels
[Which levels apply — check all that apply]
- [ ] unit: [test command or description]
- [ ] e2e: [test command or description]
- [ ] playwright-headless: [what to check in the UI]
- [ ] playwright-headed: [screenshot + vision eval]
- [ ] vision-quality: [style/visual requirements for multi-model eval]

## Context Files
[Files the worker should read before starting]
- path/to/relevant/file.py
- path/to/other/file.js

## Constraints
[Things to avoid, style requirements, tech choices]
```

Write this to `$FOXTRICH_HOME/tmp/get-er-done/spec.md`.

**Help the operator write good acceptance criteria.** Bad: "it should work." Good: "the /api/health endpoint returns 200 with JSON body `{status: 'ok'}`." Push for specificity. If the operator is vague, propose concrete criteria and ask them to approve.

### Step 2: Configure the Run

Decide parameters (with the operator if needed):

| Parameter | Default | Notes |
|-----------|---------|-------|
| `--max-attempts` | 20 | Hard stop after this many failed cycles |
| `--worker-model` | `sonnet` | Upgrades to strongest model on circuit breaker or first 2 attempts |
| `--tester-model` | `sonnet` | Independent evaluator |
| `--vision-models` | `google,openai` | For screenshot evaluation (multi-model for objectivity) |
| `--escalate-at` | 3 | After N same-category failures, reframe |
| `--cli` | `claude` | CLI tool name — change for different model providers |
| `--spec` | `$FOXTRICH_HOME/tmp/get-er-done/spec.md` | Task spec path |
| `--run-dir` | `$FOXTRICH_HOME/tmp/get-er-done` | Output directory for logs, results, screenshots |
| `--budget` | none | Optional max USD cap (placeholder) |

### Step 3: Launch the Runner

```bash
python3 $FOXTRICH_HOME/skills/get-er-done/scripts/runner.py \
  --spec $FOXTRICH_HOME/tmp/get-er-done/spec.md \
  --max-attempts 20 \
  --worker-model sonnet \
  --tester-model sonnet
```

Launch this in the background. The runner handles everything:

1. **Worker session**: `{cli} -p --dangerously-skip-permissions --model {model}` with the task + previous failure context
2. **Tester session**: `{cli} -p --dangerously-skip-permissions --model {model}` with acceptance criteria + "verify this works"
3. **Escalation**: If tester says FAIL, classify the failure, feed terse diagnosis to next worker
4. **Circuit breaker**: After `--escalate-at` same-category failures, upgrade to strongest model and reframe
5. **Vision tribunal**: When headed tests pass, screenshots go to multiple vision models for quality check
6. **Exit**: When all acceptance criteria pass, or max attempts exhausted

### Step 4: Monitor (Optional)

While the runner works, you can:
- `tail -f $FOXTRICH_HOME/tmp/get-er-done/run.log` for live progress
- `cat $FOXTRICH_HOME/tmp/get-er-done/results.json` for structured status
- The runner prints a summary line after each cycle

### Step 5: Report

When the runner completes, read `results.json` and report to the operator:
- PASS/FAIL overall
- Number of attempts taken
- What was fixed along the way
- Any circuit breaker events
- Vision tribunal results if applicable

## Model Escalation Logic

The runner manages model selection automatically:

- **All attempts**: Use configured `--worker-model` (Sonnet by default — cost-responsible)
- **Circuit breaker fires**: Upgrade to strongest model (Opus) for the reframe attempt
- **After successful reframe**: Drop back to configured model
- **Optional early strong start**: Pass `--early-strong-attempts 2` to use Opus for the first 2 attempts if the task needs strong initial understanding (costs more, off by default)

The tester can also recommend escalation by including `RECOMMEND_ESCALATION: yes` in its output when it detects failures are architectural rather than superficial.

## Test Level Escalation

Tests run in order. Each level only fires if all previous levels pass:

1. **unit** — Run the specified test command. Fastest feedback.
2. **e2e** — Integration tests, API checks.
3. **playwright-headless** — Render the UI, check DOM state, basic assertions.
4. **playwright-headed** — Full render, capture screenshots.
5. **vision-quality** — Send screenshots to multiple vision models for usability and visual quality evaluation against the spec's criteria.

Not all levels are required — the spec defines which apply. A CLI tool with no UI skips levels 3-5.

## File Layout

```
$FOXTRICH_HOME/tmp/get-er-done/
├── spec.md              # Task specification (you write this)
├── run.log              # Live log from runner
├── results.json         # Structured results
├── screenshots/         # Captured during headed tests
└── attempts/            # Per-attempt worker/tester transcripts
    ├── 001-worker.txt
    ├── 001-tester.txt
    ├── 001-diagnosis.json
    └── ...
```

## Environment Requirements

- **CLI tool**: `claude` (default) or another provider's CLI, configurable via `--cli`
- **Vision APIs** (optional): Set `GOOGLE_API_KEY` and/or `OPENAI_API_KEY` environment variables for vision tribunal
- **Playwright** (optional): Install if using headless/headed test levels

## References

- `scripts/runner.py` — The outer loop. Run with `--help` for full options.
- `references/worker-prompt-template.md` — Template for worker session prompts.
- `references/tester-prompt-template.md` — Template for tester session prompts.

$ARGUMENTS
