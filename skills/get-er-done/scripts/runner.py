#!/usr/bin/env python3
"""
get-er-done runner — autonomous implement-test-fix loop (Foxtrich portable version).

Invokes separate CLI sessions for working and testing.
The loop cannot exit until acceptance tests pass or circuit breaker fires.

Key differences from Fauna's version:
- Uses $FOXTRICH_HOME for paths (fallback to current directory)
- Vision API keys from environment variables only (GOOGLE_API_KEY, OPENAI_API_KEY)
- CLI tool name configurable via --cli (default: "claude")
- No hardcoded Fauna-specific paths

Usage:
    python3 runner.py --spec spec.md
    python3 runner.py --spec spec.md --max-attempts 25 --worker-model opus
    python3 runner.py --spec spec.md --cli codex --worker-model o3
    python3 runner.py --help
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Optional


# ============================================================
# CONFIGURATION
# ============================================================

def get_foxtrich_home() -> Path:
    """Resolve $FOXTRICH_HOME, falling back to current directory."""
    env_val = os.environ.get("FOXTRICH_HOME", "")
    if env_val:
        return Path(env_val)
    return Path.cwd()


SKILL_DIR = Path(__file__).parent.parent

# Vision model configs for screenshot evaluation.
# Keys come exclusively from environment variables.
VISION_PROVIDERS = {
    "google": {
        "env_key": "GOOGLE_API_KEY",
        "model": "gemini-2.5-flash",
        "api": "google",
    },
    "openai": {
        "env_key": "OPENAI_API_KEY",
        "model": "gpt-4o",
        "api": "openai",
    },
}


# ============================================================
# HELPERS
# ============================================================

def log(msg: str, run_dir: Path):
    """Append timestamped message to run log and print to stdout."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    log_file = run_dir / "run.log"
    with open(log_file, "a") as f:
        f.write(line + "\n")


def load_key(provider: str) -> Optional[str]:
    """Load a vision API key from environment variables."""
    cfg = VISION_PROVIDERS.get(provider)
    if not cfg:
        return None
    return os.environ.get(cfg["env_key"], None) or None


def parse_spec(spec_path: Path) -> dict:
    """Parse the task spec markdown into structured fields.

    Expected format: markdown with ## headers for Objective, Working Directory,
    Acceptance Criteria, Test Levels, Context Files, Constraints.
    """
    text = spec_path.read_text()
    spec = {"raw": text, "path": str(spec_path)}

    # Extract sections by ## headers
    sections = {}
    current = None
    lines = []
    for line in text.split("\n"):
        if line.startswith("## "):
            if current:
                sections[current] = "\n".join(lines).strip()
            current = line[3:].strip().lower()
            lines = []
        else:
            lines.append(line)
    if current:
        sections[current] = "\n".join(lines).strip()

    spec["objective"] = sections.get("objective", "")
    spec["working_dir"] = sections.get("working directory", os.getcwd())
    spec["acceptance_criteria"] = sections.get("acceptance criteria", "")
    spec["test_levels"] = sections.get("test levels", "")
    spec["context_files"] = sections.get("context files", "")
    spec["constraints"] = sections.get("constraints", "")

    # Parse which test levels are active (marked with [x] or [X])
    spec["active_levels"] = []
    for level in ["unit", "e2e", "playwright-headless", "playwright-headed", "vision-quality"]:
        if f"[x] {level}" in spec["test_levels"].lower() or f"[X] {level}" in spec["test_levels"]:
            spec["active_levels"].append(level)

    return spec


def select_worker_model(attempt: int, max_early_strong: int, default_model: str,
                        strong_model: str, circuit_breaker_fired: bool) -> str:
    """Pick worker model based on attempt number and state.

    Uses the strongest model for early attempts and circuit breaker events,
    then drops to the default (cheaper) model for incremental fixes.
    """
    if circuit_breaker_fired:
        return strong_model
    if attempt <= max_early_strong:
        return strong_model
    return default_model


def build_worker_prompt(spec: dict, failure_context: str, reframe: str) -> str:
    """Build the prompt for a worker session."""
    reframe_section = ""
    if reframe:
        reframe_section = f"""
## CIRCUIT BREAKER — REFRAME REQUIRED
The previous approach has failed repeatedly. The frame is wrong. Do NOT continue with small fixes.
Instead, reconsider the architecture:

{reframe}

Step back. Question what assumption all previous attempts shared. Try a fundamentally different approach.
"""

    return f"""You are a worker agent in a get-er-done loop. Your job is to implement or fix code to meet acceptance criteria. You will be evaluated by a separate, independent tester — do not self-certify.

## Task Spec
{spec['raw']}

## Previous Failure Context
{failure_context if failure_context else "This is the first attempt. No previous failures."}

## Instructions
1. Read the relevant context files listed in the spec.
2. Implement the changes needed to meet ALL acceptance criteria.
3. If there was a previous failure, focus on fixing THAT specific issue.
4. Run any unit/E2E tests yourself as a sanity check before finishing.
5. Do NOT mark anything as done. The tester decides.
6. Be concise in your output. Describe what you changed and why.

## Working Directory
{spec['working_dir']}

{reframe_section}"""


def build_tester_prompt(spec: dict, attempt: int, screenshots_dir: str) -> str:
    """Build the prompt for a tester session."""
    return f"""You are an independent tester in a get-er-done loop (attempt #{attempt}). Your job is to verify whether acceptance criteria are met. You are NOT the worker — you did not write this code. Be skeptical. Reality says NO until proven otherwise.

## Task Spec
{spec['raw']}

## Instructions
1. Read the acceptance criteria carefully.
2. For each test level marked active, run the appropriate checks in order.
3. For each criterion, report PASS or FAIL with evidence (command output, error messages, observed behavior).
4. If a test level requires Playwright, write and run a Playwright script. Save screenshots to {screenshots_dir}.
5. Do NOT fix anything. Do NOT suggest fixes. Just report what works and what doesn't.
6. If you detect the same failure as previous attempts, note this — it signals the frame may be wrong.

## Output Format
End your response with EXACTLY this structured block (the runner parses it):

---RESULTS---
OVERALL: PASS or FAIL
CRITERIA:
1. [criterion] — PASS/FAIL — [evidence]
2. [criterion] — PASS/FAIL — [evidence]
FAILURE_CATEGORY: same_bug | new_bug | regression | flaky | architectural | none
FAILURE_SUMMARY: [one-line description, or "all passing"]
RECOMMEND_ESCALATION: yes | no
SCREENSHOTS: [comma-separated paths, or "none"]
---END---

## Working Directory
{spec['working_dir']}"""


def invoke_cli(cli: str, prompt: str, model: str, working_dir: str,
               output_path: Path, extra_flags: list = None,
               timeout: int = 600) -> str:
    """Invoke the CLI tool in print mode and return output.

    The CLI tool (e.g. claude, codex) is called with -p for print mode,
    --dangerously-skip-permissions for autonomous operation,
    and --model for model selection.
    """
    cmd = [
        cli, "-p",
        "--dangerously-skip-permissions",
        "--model", model,
    ]

    # Some CLIs support --no-session-persistence; add it if using claude
    if cli == "claude":
        cmd.append("--no-session-persistence")

    if extra_flags:
        cmd.extend(extra_flags)

    env = os.environ.copy()
    try:
        result = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            cwd=working_dir,
            timeout=timeout,
            env=env,
        )
        output = result.stdout
        if result.stderr:
            output += f"\n\n--- STDERR ---\n{result.stderr}"

        # Save transcript
        output_path.write_text(output)
        return output

    except subprocess.TimeoutExpired:
        msg = f"TIMEOUT after {timeout}s"
        output_path.write_text(msg)
        return msg
    except FileNotFoundError:
        msg = f"ERROR: CLI tool '{cli}' not found. Is it installed and on PATH?"
        output_path.write_text(msg)
        return msg
    except Exception as e:
        msg = f"ERROR: {e}"
        output_path.write_text(msg)
        return msg


def parse_tester_output(output: str) -> dict:
    """Parse the structured results block from tester output.

    Looks for the ---RESULTS--- / ---END--- delimited block first,
    then falls back to loose field matching if the block isn't found.
    """
    result = {
        "overall": "FAIL",
        "criteria": [],
        "failure_category": "unknown",
        "failure_summary": "Could not parse tester output",
        "recommend_escalation": False,
        "screenshots": [],
    }

    # Try to find the structured block
    match = re.search(r"---RESULTS---\s*\n(.*?)---END---", output, re.DOTALL)
    if not match:
        # Fallback: look for fields anywhere in the output
        overall_match = re.search(r"OVERALL:\s*(PASS|FAIL)", output, re.IGNORECASE)
        if overall_match:
            result["overall"] = overall_match.group(1).upper()
        cat_match = re.search(r"FAILURE_CATEGORY:\s*(\S+)", output, re.IGNORECASE)
        if cat_match:
            result["failure_category"] = cat_match.group(1).lower()
        sum_match = re.search(r"FAILURE_SUMMARY:\s*(.+)", output, re.IGNORECASE)
        if sum_match:
            result["failure_summary"] = sum_match.group(1).strip()
        esc_match = re.search(r"RECOMMEND_ESCALATION:\s*(yes|no)", output, re.IGNORECASE)
        if esc_match:
            result["recommend_escalation"] = esc_match.group(1).lower() == "yes"
        shots_match = re.search(r"SCREENSHOTS:\s*(.+)", output, re.IGNORECASE)
        if shots_match:
            shots = shots_match.group(1).strip()
            if shots.lower() != "none":
                result["screenshots"] = [s.strip() for s in shots.split(",") if s.strip()]
        return result

    block = match.group(1)

    # Parse each field from the structured block
    m = re.search(r"OVERALL:\s*(PASS|FAIL)", block, re.IGNORECASE)
    if m:
        result["overall"] = m.group(1).upper()

    m = re.search(r"FAILURE_CATEGORY:\s*(\S+)", block, re.IGNORECASE)
    if m:
        result["failure_category"] = m.group(1).lower().strip()

    m = re.search(r"FAILURE_SUMMARY:\s*(.+)", block, re.IGNORECASE)
    if m:
        result["failure_summary"] = m.group(1).strip()

    m = re.search(r"RECOMMEND_ESCALATION:\s*(yes|no)", block, re.IGNORECASE)
    if m:
        result["recommend_escalation"] = m.group(1).lower() == "yes"

    m = re.search(r"SCREENSHOTS:\s*(.+)", block, re.IGNORECASE)
    if m:
        shots = m.group(1).strip()
        if shots.lower() != "none":
            result["screenshots"] = [s.strip() for s in shots.split(",") if s.strip()]

    return result


def vision_evaluate(screenshots: list, spec: dict, vision_models: list,
                    run_dir: Path) -> dict:
    """Send screenshots to multiple vision models for quality evaluation.

    Returns a dict of {provider: {status, verdict, raw?}} results.
    Requires GOOGLE_API_KEY and/or OPENAI_API_KEY environment variables.
    """
    import base64

    results = {}
    criteria = spec.get("acceptance_criteria", "No specific visual criteria.")

    for provider_name in vision_models:
        if provider_name not in VISION_PROVIDERS:
            results[provider_name] = {"status": "unknown_provider", "verdict": "SKIP"}
            continue

        key = load_key(provider_name)
        if not key:
            results[provider_name] = {"status": "no_key", "verdict": "SKIP"}
            continue

        cfg = VISION_PROVIDERS[provider_name]

        # Encode screenshots as base64
        images = []
        for spath in screenshots:
            p = Path(spath)
            if p.exists():
                b64 = base64.b64encode(p.read_bytes()).decode()
                ext = p.suffix.lower().lstrip(".")
                mime = {
                    "png": "image/png",
                    "jpg": "image/jpeg",
                    "jpeg": "image/jpeg",
                }.get(ext, "image/png")
                images.append({"b64": b64, "mime": mime})

        if not images:
            results[provider_name] = {"status": "no_images", "verdict": "SKIP"}
            continue

        eval_prompt = f"""Evaluate these screenshots against the following acceptance criteria.
Be strict — the goal is to catch problems, not to be encouraging.

Acceptance Criteria:
{criteria}

For each criterion that has a visual component, report PASS or FAIL with reasoning.
Also evaluate overall usability: layout, readability, visual hierarchy, obvious bugs.

End with: VISION_VERDICT: PASS or FAIL"""

        try:
            if cfg["api"] == "google":
                verdict = _vision_google(key, cfg["model"], images, eval_prompt)
            elif cfg["api"] == "openai":
                verdict = _vision_openai(key, cfg["model"], images, eval_prompt)
            else:
                verdict = "SKIP"

            is_pass = "VISION_VERDICT: PASS" in verdict.upper() if isinstance(verdict, str) else False
            results[provider_name] = {
                "status": "ok",
                "verdict": "PASS" if is_pass else "FAIL",
                "raw": verdict[:2000],  # truncate for logging
            }

        except Exception as e:
            results[provider_name] = {"status": "error", "verdict": "SKIP", "error": str(e)}

    # Persist vision results
    (run_dir / "vision_results.json").write_text(json.dumps(results, indent=2))
    return results


def _vision_google(key: str, model: str, images: list, prompt: str) -> str:
    """Call Gemini vision API."""
    parts = [{"text": prompt}]
    for img in images:
        parts.append({
            "inline_data": {
                "mime_type": img["mime"],
                "data": img["b64"],
            }
        })

    payload = json.dumps({
        "contents": [{"parts": parts}],
        "generationConfig": {"maxOutputTokens": 2000},
    }).encode()

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    return data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")


def _vision_openai(key: str, model: str, images: list, prompt: str) -> str:
    """Call OpenAI vision API."""
    content = [{"type": "text", "text": prompt}]
    for img in images:
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:{img['mime']};base64,{img['b64']}"},
        })

    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "max_tokens": 2000,
    }).encode()

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"]


# ============================================================
# MAIN LOOP
# ============================================================

def run(args):
    spec_path = Path(args.spec).resolve()
    if not spec_path.exists():
        print(f"ERROR: Spec file not found: {spec_path}", file=sys.stderr)
        sys.exit(1)

    spec = parse_spec(spec_path)
    working_dir = spec["working_dir"].strip()

    # Set up run directory
    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    attempts_dir = run_dir / "attempts"
    attempts_dir.mkdir(exist_ok=True)
    screenshots_dir = run_dir / "screenshots"
    screenshots_dir.mkdir(exist_ok=True)

    vision_models = [m.strip() for m in args.vision_models.split(",") if m.strip()]

    # Initialize results tracking
    results = {
        "spec": str(spec_path),
        "cli": args.cli,
        "started": datetime.now().isoformat(),
        "max_attempts": args.max_attempts,
        "worker_model_default": args.worker_model,
        "strong_model": args.strong_model,
        "tester_model": args.tester_model,
        "attempts": [],
        "status": "running",
        "circuit_breaker_events": [],
    }

    def save_results():
        (run_dir / "results.json").write_text(json.dumps(results, indent=2))

    save_results()
    log(f"=== GET-ER-DONE started ===", run_dir)
    log(f"Spec: {spec_path}", run_dir)
    log(f"CLI: {args.cli}", run_dir)
    log(f"Working dir: {working_dir}", run_dir)
    log(f"Max attempts: {args.max_attempts}", run_dir)
    log(f"Models: worker={args.worker_model}, strong={args.strong_model}, tester={args.tester_model}", run_dir)
    log(f"Active test levels: {spec['active_levels']}", run_dir)

    # Track failure categories for circuit breaker
    consecutive_same_category = 0
    last_category = None
    circuit_breaker_fired = False
    reframe_context = ""
    failure_context = ""

    for attempt in range(1, args.max_attempts + 1):
        log(f"\n--- Attempt {attempt}/{args.max_attempts} ---", run_dir)

        # Select worker model
        model = select_worker_model(
            attempt, args.early_strong_attempts, args.worker_model,
            args.strong_model, circuit_breaker_fired,
        )
        circuit_breaker_fired = False  # reset after one strong-model attempt
        log(f"Worker model: {model}", run_dir)

        # --- WORKER PHASE ---
        worker_prompt = build_worker_prompt(spec, failure_context, reframe_context)
        reframe_context = ""  # clear after use
        worker_output_path = attempts_dir / f"{attempt:03d}-worker.txt"

        log("Invoking worker...", run_dir)
        t0 = time.time()
        worker_output = invoke_cli(
            args.cli, worker_prompt, model, working_dir, worker_output_path,
            timeout=args.worker_timeout,
        )
        worker_time = time.time() - t0
        log(f"Worker done ({worker_time:.0f}s, {len(worker_output)} chars)", run_dir)

        # --- TESTER PHASE ---
        tester_prompt = build_tester_prompt(spec, attempt, str(screenshots_dir))
        tester_output_path = attempts_dir / f"{attempt:03d}-tester.txt"

        log(f"Invoking tester (model: {args.tester_model})...", run_dir)
        t0 = time.time()
        tester_output = invoke_cli(
            args.cli, tester_prompt, args.tester_model, working_dir, tester_output_path,
            timeout=args.tester_timeout,
        )
        tester_time = time.time() - t0
        log(f"Tester done ({tester_time:.0f}s)", run_dir)

        # --- PARSE RESULTS ---
        tester_result = parse_tester_output(tester_output)
        diagnosis_path = attempts_dir / f"{attempt:03d}-diagnosis.json"
        diagnosis_path.write_text(json.dumps(tester_result, indent=2))

        attempt_record = {
            "attempt": attempt,
            "worker_model": model,
            "tester_model": args.tester_model,
            "overall": tester_result["overall"],
            "failure_category": tester_result["failure_category"],
            "failure_summary": tester_result["failure_summary"],
            "recommend_escalation": tester_result["recommend_escalation"],
            "worker_time": round(worker_time, 1),
            "tester_time": round(tester_time, 1),
        }
        results["attempts"].append(attempt_record)
        save_results()

        log(f"Result: {tester_result['overall']} | Category: {tester_result['failure_category']} | {tester_result['failure_summary']}", run_dir)

        # --- CHECK FOR PASS ---
        if tester_result["overall"] == "PASS":
            # Vision tribunal if applicable
            if "vision-quality" in spec["active_levels"] and tester_result["screenshots"]:
                log("Running vision tribunal...", run_dir)
                vision_results = vision_evaluate(
                    tester_result["screenshots"], spec, vision_models, run_dir,
                )
                vision_fails = [p for p, r in vision_results.items() if r["verdict"] == "FAIL"]
                if vision_fails:
                    log(f"Vision FAIL from: {vision_fails}", run_dir)
                    failure_context = (
                        f"Tests pass but vision tribunal failed. "
                        f"Models that rejected: {vision_fails}. "
                        f"Details in {run_dir}/vision_results.json"
                    )
                    tester_result["overall"] = "FAIL"
                    tester_result["failure_category"] = "new_bug"
                    tester_result["failure_summary"] = f"Vision quality check failed: {vision_fails}"
                    attempt_record["vision_results"] = {
                        p: r["verdict"] for p, r in vision_results.items()
                    }
                    save_results()
                    continue
                else:
                    log("Vision tribunal: ALL PASS", run_dir)

            # SUCCESS
            log(f"\n=== PASS on attempt {attempt} ===", run_dir)
            results["status"] = "pass"
            results["completed"] = datetime.now().isoformat()
            results["total_attempts"] = attempt
            save_results()
            return

        # --- HANDLE FAILURE ---

        # Build terse failure context for next worker (NOT full transcript)
        failure_context = (
            f"Attempt {attempt} FAILED.\n"
            f"Category: {tester_result['failure_category']}\n"
            f"Summary: {tester_result['failure_summary']}\n"
            f"Escalation recommended: {tester_result['recommend_escalation']}"
        )

        # Circuit breaker logic: track consecutive same-category failures
        cat = tester_result["failure_category"]
        if cat == last_category and cat != "none":
            consecutive_same_category += 1
        else:
            consecutive_same_category = 1
            last_category = cat

        if consecutive_same_category >= args.escalate_at or tester_result["recommend_escalation"]:
            log(f"CIRCUIT BREAKER — {consecutive_same_category} consecutive '{cat}' failures", run_dir)
            circuit_breaker_fired = True
            cb_count = consecutive_same_category
            consecutive_same_category = 0

            reframe_context = (
                f"CIRCUIT BREAKER FIRED after {cb_count} consecutive failures "
                f"of category '{cat}'.\n"
                f"Last failure summaries:\n"
            )
            for prev in results["attempts"][-3:]:
                reframe_context += f"  - Attempt {prev['attempt']}: {prev['failure_summary']}\n"
            reframe_context += (
                "\nThe frame is wrong. All previous attempts shared an assumption "
                "that isn't working. Question it. Try something fundamentally different."
            )

            results["circuit_breaker_events"].append({
                "attempt": attempt,
                "category": cat,
                "consecutive": cb_count,
            })
            save_results()

    # --- MAX ATTEMPTS EXHAUSTED ---
    log(f"\n=== EXHAUSTED — {args.max_attempts} attempts, no pass ===", run_dir)
    results["status"] = "exhausted"
    results["completed"] = datetime.now().isoformat()
    results["total_attempts"] = args.max_attempts
    save_results()


# ============================================================
# CLI
# ============================================================

def main():
    foxtrich_home = get_foxtrich_home()
    default_run_dir = str(foxtrich_home / "tmp" / "get-er-done")
    default_spec = str(foxtrich_home / "tmp" / "get-er-done" / "spec.md")

    parser = argparse.ArgumentParser(
        description="get-er-done: autonomous implement-test-fix loop (Foxtrich portable)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Environment:
  FOXTRICH_HOME    Base directory (default: current directory)
  GOOGLE_API_KEY   Google/Gemini API key for vision tribunal
  OPENAI_API_KEY   OpenAI API key for vision tribunal

Examples:
  %(prog)s --spec {default_spec}
  %(prog)s --spec spec.md --max-attempts 25 --worker-model opus
  %(prog)s --spec spec.md --cli codex --strong-model o3
  FOXTRICH_HOME=/opt/mybot %(prog)s --spec spec.md
        """,
    )
    parser.add_argument("--spec", default=default_spec,
                        help=f"Path to task spec markdown file (default: {default_spec})")
    parser.add_argument("--cli", default="claude",
                        help="CLI tool name — e.g. 'claude', 'codex', or a custom wrapper (default: claude)")
    parser.add_argument("--max-attempts", type=int, default=20,
                        help="Maximum worker-tester cycles (default: 20)")
    parser.add_argument("--worker-model", default="sonnet",
                        help="Default worker model for attempts after early phase (default: sonnet)")
    parser.add_argument("--strong-model", default="opus",
                        help="Strongest model, used for early attempts and circuit breaker (default: opus)")
    parser.add_argument("--tester-model", default="sonnet",
                        help="Tester model (default: sonnet)")
    parser.add_argument("--vision-models", default="google,openai",
                        help="Comma-separated vision providers for screenshot eval (default: google,openai)")
    parser.add_argument("--escalate-at", type=int, default=3,
                        help="Circuit breaker after N same-category failures (default: 3)")
    parser.add_argument("--early-strong-attempts", type=int, default=0,
                        help="Use strong model for first N attempts (default: 0 — Sonnet throughout, Opus only on circuit breaker)")
    parser.add_argument("--run-dir", default=default_run_dir,
                        help=f"Directory for logs, results, screenshots (default: {default_run_dir})")
    parser.add_argument("--worker-timeout", type=int, default=600,
                        help="Worker session timeout in seconds (default: 600)")
    parser.add_argument("--tester-timeout", type=int, default=300,
                        help="Tester session timeout in seconds (default: 300)")
    parser.add_argument("--budget", type=float, default=None,
                        help="Max USD budget (not yet enforced — placeholder)")

    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
