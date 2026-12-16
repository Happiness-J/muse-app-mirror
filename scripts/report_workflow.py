"""Create, update, or close the fixed mirror-failure issue."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

FAILURE_TITLE = "Mirror workflow failed"


def run_gh(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["gh", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def open_failure_issue(repo: str, gh=run_gh) -> dict | None:
    completed = gh(
        [
            "issue",
            "list",
            "--repo",
            repo,
            "--state",
            "open",
            "--search",
            f"in:title {FAILURE_TITLE}",
            "--json",
            "number,title",
            "--limit",
            "20",
        ]
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"gh issue list failed: {detail}")
    matches = [
        issue
        for issue in json.loads(completed.stdout or "[]")
        if issue.get("title") == FAILURE_TITLE
    ]
    return matches[0] if matches else None


def failed_step_names(repo: str, run_id: str, gh=run_gh) -> list[str]:
    completed = gh(
        [
            "api",
            f"repos/{repo}/actions/runs/{run_id}/jobs",
            "--jq",
            ".jobs[] | {name, steps: [.steps[] | select(.conclusion == \"failure\") | .name]}",
        ]
    )
    if completed.returncode != 0 or not completed.stdout.strip():
        return []
    names: list[str] = []
    payload = completed.stdout.strip()
    jobs = json.loads(payload) if payload.startswith("[") else [json.loads(line) for line in payload.splitlines() if line.strip()]
    for job in jobs:
        for step in job.get("steps") or []:
            if step:
                names.append(f"{job.get('name')} / {step}")
    return names


def failure_body(run_url: str, steps: list[str], workflow: str, event: str, ref: str, sha: str) -> str:
    lines = [
        "Mirror workflow run failed.",
        "",
        f"- Run: {run_url}",
        f"- Workflow: {workflow}",
        f"- Event: {event}",
        f"- Ref: {ref}",
        f"- SHA: {sha}",
        "",
        "Failed steps:",
    ]
    lines.extend(f"- {step}" for step in (steps or ["(failed step name was not available yet)"]))
    return "\n".join(lines) + "\n"


def report_failure(repo: str, run_url: str, body: str, gh=run_gh) -> str:
    existing = open_failure_issue(repo, gh)
    if existing:
        number = str(existing["number"])
        completed = gh(["issue", "comment", number, "--repo", repo, "--body", body])
        if completed.returncode != 0:
            raise RuntimeError((completed.stderr or completed.stdout).strip())
        return f"commented:{number}"
    completed = gh(["issue", "create", "--repo", repo, "--title", FAILURE_TITLE, "--body", body])
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    return "created:" + (completed.stdout or "").strip()


def close_failure(repo: str, run_url: str, gh=run_gh) -> str:
    existing = open_failure_issue(repo, gh)
    if not existing:
        return "none"
    number = str(existing["number"])
    comment = gh(
        [
            "issue",
            "comment",
            number,
            "--repo",
            repo,
            "--body",
            f"Mirror workflow succeeded again.\n\n- Run: {run_url}\n",
        ]
    )
    if comment.returncode != 0:
        raise RuntimeError((comment.stderr or comment.stdout).strip())
    closed = gh(
        [
            "issue",
            "close",
            number,
            "--repo",
            repo,
            "--reason",
            "completed",
            "--comment",
            f"Closed after a successful mirror run: {run_url}",
        ]
    )
    if closed.returncode != 0:
        raise RuntimeError((closed.stderr or closed.stdout).strip())
    return f"closed:{number}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("failure", "success"))
    parser.add_argument("--repo", default=os.environ.get("GH_REPO", ""))
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""))
    parser.add_argument("--run-url", default="")
    parser.add_argument("--workflow", default=os.environ.get("GITHUB_WORKFLOW", ""))
    parser.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", ""))
    parser.add_argument("--ref", default=os.environ.get("GITHUB_REF", ""))
    parser.add_argument("--sha", default=os.environ.get("GITHUB_SHA", ""))
    args = parser.parse_args(argv)
    if not args.repo:
        raise RuntimeError("GH_REPO is required")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    run_url = args.run_url or f"{server}/{args.repo}/actions/runs/{args.run_id}"
    if args.action == "success":
        print(close_failure(args.repo, run_url))
        return 0
    steps = failed_step_names(args.repo, args.run_id) if args.run_id else []
    body = failure_body(run_url, steps, args.workflow, args.event, args.ref, args.sha)
    print(report_failure(args.repo, run_url, body))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"report_workflow.py failed: {error}", file=sys.stderr)
        raise SystemExit(1)
