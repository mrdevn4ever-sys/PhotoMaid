#!/usr/bin/env python3
"""One-shot, bounded retry for a *completed* GitHub locale run not acquired by a runner.

Run periodically from an external scheduler; a GitHub job that never acquires a
runner cannot restart itself. Never retries a test, build, or provenance failure.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def gh_json(endpoint: str) -> dict:
    result = subprocess.run(["gh", "api", endpoint], text=True, capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError(f"gh api failed ({result.returncode}): {result.stderr.strip()}")
    return json.loads(result.stdout)


def run_jobs(repo: str, run_id: int, attempt: int) -> list[dict]:
    jobs: list[dict] = []
    page = 1
    while True:
        data = gh_json(f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100&page={page}")
        batch = data.get("jobs")
        if not isinstance(batch, list):
            raise ValueError("Missing jobs list in GitHub API response")
        jobs.extend(batch)
        if len(batch) < 100:
            if len(jobs) != data.get("total_count"):
                raise ValueError(f"GitHub job count disagrees: {len(jobs)} != {data.get('total_count')}")
            return jobs
        page += 1


def classify(run: dict, jobs: list[dict]) -> tuple[str, list[str]]:
    if run.get("status") != "completed":
        return "pending", []
    if run.get("conclusion") == "success":
        return "complete", []
    failed = [job for job in jobs if job.get("conclusion") == "failure"]
    if not failed:
        return "blocked", ["run failed but no failed jobs are reported"]
    retryable = [
        job for job in failed
        if not job.get("runner_name") and "macos-26" in job.get("labels", [])
        and not job.get("steps")
    ]
    if len(retryable) != len(failed):
        return "blocked", [
            f"{job.get('name')}: runner={job.get('runner_name')!r}, steps={len(job.get('steps') or [])}"
            for job in failed if job not in retryable
        ]
    return "retryable", [f"{job.get('name')} (id={job.get('id')})" for job in retryable]


def read_state(path: Path, run_id: int) -> dict:
    if not path.exists():
        return {"run_id": run_id, "attempts_requested": []}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("run_id") != run_id or not isinstance(state.get("attempts_requested"), list):
        raise ValueError("Retry state belongs to a different run or has invalid schema")
    return state


def write_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", encoding="utf-8") as stream:
        json.dump(state, stream, sort_keys=True, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def check(args: argparse.Namespace) -> dict:
    endpoint = f"repos/{args.repo}/actions/runs/{args.run_id}"
    run = gh_json(endpoint)
    for key, wanted in (("path", args.workflow_path), ("head_branch", args.branch),
                        ("head_sha", args.sha), ("id", args.run_id)):
        if run.get(key) != wanted:
            raise ValueError(f"Wrong run {key}: {run.get(key)!r} != {wanted!r}")
    if run.get("event") != "workflow_dispatch":
        raise ValueError(f"Wrong run event: {run.get('event')!r}")
    attempt = run.get("run_attempt")
    if not isinstance(attempt, int) or attempt < 1:
        raise ValueError("Missing positive run_attempt")
    jobs = run_jobs(args.repo, args.run_id, attempt) if run.get("status") == "completed" else []
    state = read_state(args.state, args.run_id)
    verdict, details = classify(run, jobs)
    result = {"run_id": args.run_id, "attempt": attempt, "status": verdict, "details": details}
    if verdict != "retryable":
        return result
    if attempt in state["attempts_requested"]:
        return {**result, "status": "retry_previously_requested"}
    if len(state["attempts_requested"]) >= args.max_retries:
        return {**result, "status": "retry_limit_reached"}
    if args.dry_run:
        return {**result, "status": "dry_run_retryable"}
    # Reserve the attempt before calling GitHub to prevent duplicate dispatches on a crash.
    state["attempts_requested"].append(attempt)
    state["last_failed_job_names"] = details
    write_state(args.state, state)
    rerun = subprocess.run(
        ["gh", "run", "rerun", str(args.run_id), "--failed", "--repo", args.repo],
        text=True, capture_output=True, check=False,
    )
    if rerun.returncode:
        raise RuntimeError(f"Rerun failed ({rerun.returncode}); state reserved for manual review: {rerun.stderr.strip()}")
    # Read back the exact run; the new attempt may still be queued by GitHub.
    updated = gh_json(endpoint)
    observed = isinstance(updated.get("run_attempt"), int) and updated["run_attempt"] > attempt
    return {**result, "status": "retry_requested" if observed else "rerun_api_accepted_unconfirmed",
            "readback_attempt": updated.get("run_attempt"), "readback_status": updated.get("status")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--sha", required=True, help="Exact 40-character capture commit SHA")
    parser.add_argument("--branch", default="hermes/store-concept-a-en")
    parser.add_argument("--workflow-path", default=".github/workflows/app-store-refresh.yml")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.run_id < 1 or args.max_retries not in (0, 1, 2) or re.fullmatch('[0-9a-f]{40}', args.sha) is None:
        parser.error("run-id must be positive, sha a full lowercase commit, max-retries 0, 1 or 2")
    try:
        result = check(args)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        if result["status"] in {"blocked", "retry_limit_reached"}:
            sys.exit(2)
    except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
