#!/usr/bin/env python3
"""Offline tests for fail-closed runner-acquisition retry decisions."""
from __future__ import annotations

from argparse import Namespace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import retry_unacquired_l10n_run as retry


REPO = "mrdevn4ever-sys/PhotoMaid"
RUN = {"id": 123, "path": ".github/workflows/app-store-refresh.yml",
       "head_branch": "hermes/store-concept-a-en", "head_sha": "a"*40,
       "event": "workflow_dispatch", "run_attempt": 1, "status": "completed", "conclusion": "failure"}
UNACQUIRED = {"id": 42, "name": "capture (macos shard)", "conclusion": "failure",
              "runner_name": None, "labels": ["macos-26"], "steps": None}


class RetryUnacquiredTests(unittest.TestCase):
    def test_unacquired_runner_is_retryable(self):
        self.assertEqual(retry.classify(RUN, [UNACQUIRED])[0], "retryable")

    def test_compilation_failure_is_not_retryable(self):
        failed = {**UNACQUIRED, "runner_name": "GitHub Actions 123", "steps": [{"name": "build"}]}
        self.assertEqual(retry.classify(RUN, [failed])[0], "blocked")
        self.assertEqual(retry.classify(RUN, [UNACQUIRED, failed])[0], "blocked")

    def test_missing_jobs_is_blocked(self):
        self.assertEqual(retry.classify(RUN, [])[0], "blocked")
        self.assertEqual(retry.classify({**RUN, "status": "queued"}, [])[0], "pending")
        self.assertEqual(retry.classify({**RUN, "conclusion": "success"}, [])[0], "complete")

    def test_exact_run_and_attempt_and_no_duplicate(self):
        with tempfile.TemporaryDirectory() as root:
            args = Namespace(run_id=123, repo=REPO, branch=RUN["head_branch"], sha=RUN["head_sha"],
                             workflow_path=RUN["path"], max_retries=2,
                             state=Path(root) / "retry.json", dry_run=False)
            with patch.object(retry, "gh_json", side_effect=[RUN, {**RUN, "status": "queued", "run_attempt": 2}]), \
                 patch.object(retry, "run_jobs", return_value=[UNACQUIRED]), \
                 patch.object(retry.subprocess, "run") as shell:
                shell.return_value.returncode = 0
                self.assertEqual(retry.check(args)["status"], "retry_requested")
                self.assertEqual(json.loads(args.state.read_text())["attempts_requested"], [1])
                shell.assert_called_once()
            with patch.object(retry, "gh_json", return_value=RUN), \
                 patch.object(retry, "run_jobs", return_value=[UNACQUIRED]), \
                 patch.object(retry.subprocess, "run") as shell:
                self.assertEqual(retry.check(args)["status"], "retry_previously_requested")
                shell.assert_not_called()

    def test_successful_api_call_without_readback_is_not_confirmed(self):
        with tempfile.TemporaryDirectory() as root:
            args = Namespace(run_id=123, repo=REPO, branch=RUN["head_branch"], sha=RUN["head_sha"],
                             workflow_path=RUN["path"], max_retries=2,
                             state=Path(root) / "retry.json", dry_run=False)
            with patch.object(retry, "gh_json", side_effect=[RUN, RUN]), \
                 patch.object(retry, "run_jobs", return_value=[UNACQUIRED]), \
                 patch.object(retry.subprocess, "run") as shell:
                shell.return_value.returncode = 0
                self.assertEqual(retry.check(args)["status"], "rerun_api_accepted_unconfirmed")

    def test_reject_wrong_workflow_or_branch(self):
        with tempfile.TemporaryDirectory() as root:
            args = Namespace(run_id=123, repo=REPO, branch=RUN["head_branch"], sha=RUN["head_sha"],
                             workflow_path=RUN["path"], max_retries=2,
                             state=Path(root) / "retry.json", dry_run=False)
            with patch.object(retry, "gh_json", return_value={**RUN, "path": ".github/workflows/ci.yml"}):
                with self.assertRaises(ValueError):
                    retry.check(args)
            with patch.object(retry, "gh_json", return_value={**RUN, "head_sha": "b"*40}):
                with self.assertRaisesRegex(ValueError, "head_sha"):
                    retry.check(args)

    def test_pagination_count_mismatch_is_error(self):
        with patch.object(retry, "gh_json", return_value={"jobs": [UNACQUIRED], "total_count": 2}):
            with self.assertRaises(ValueError):
                retry.run_jobs(REPO, 123, 1)


if __name__ == "__main__":
    unittest.main()
