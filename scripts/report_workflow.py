"""Create, update, or close the fixed mirror-failure issue.

A successful mirror run also checks how long it has been since the previous
scheduled run. GitHub drops a scheduled slot without creating a run, so the
failure issue never opens for that absence. This check opens a separate issue
when that gap is past the threshold.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

FAILURE_TITLE = "Mirror workflow failed"
ABSENCE_TITLE = "Mirror schedule was absent"
RUNTIME_TITLE = "Mirror runtime version changed"
ABSENCE_GAP = "12 hours"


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


ISSUE_LIST_LIMIT = 20
COMMENT_PAGE = 100
# One probe walks at most this many comment pages. A short page ends the walk.
COMMENT_PAGE_LIMIT = 20
# `gh` prints one small JSON page. A larger stdout is not that page.
GH_JSON_MAX_BYTES = 1024 * 1024



def gh_json(stdout: str, label: str):
    """Read one `gh` JSON page, and stop past one mebibyte.

    A schedule page, issue page, comment page, or job list is small. A longer
    stdout is not loaded into the JSON parser and is not a missing page.
    """
    encoded = stdout.encode("utf-8")
    if len(encoded) > GH_JSON_MAX_BYTES:
        raise RuntimeError(f"{label}: more than {GH_JSON_MAX_BYTES} bytes")
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{label}: {error}") from error


def issue_title_query(title: str) -> str:
    """Search one exact title, not the words inside it.

    GitHub treats an unquoted title as separate words. ``Mirror workflow failed``
    then also matches ``Mirror runtime version changed``. The quotes keep the
    failure lookup on the failure issue, and the runtime lookup on its own.
    A quote or backslash inside the title ends that phrase unless it is escaped,
    so the leftover words can match a different title.
    """
    escaped = title.replace("\\", "\\\\").replace('"', '\\"')
    return f'in:title \"{escaped}\"'


def list_titled_issues(repo: str, title: str, state: str, gh) -> list[dict]:
    """Return every issue in this search whose title matches exactly.

    GitHub search returns at most 20 rows. ``gh issue list --limit`` stops
    inside that page, so a larger limit still hides a later exact title.
    Closing or commenting from the first page then leaves that copy alone,
    or treats the title as absent and opens another. The next page asks for
    issue numbers above the highest number already returned. A short page is
    the end. The same number is not returned twice.
    """
    found: list[dict] = []
    seen: set[int] = set()
    after = 0
    for _page in range(1, ISSUE_LIST_LIMIT + 1):
        query = issue_title_query(title)
        if after:
            query = f"{query} number:>{after}"
        completed = gh(
            [
                "issue",
                "list",
                "--repo",
                repo,
                "--state",
                state,
                "--search",
                query,
                "--json",
                "number,title",
                "--limit",
                str(ISSUE_LIST_LIMIT),
            ]
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            raise RuntimeError(f"gh issue list failed: {detail}")
        page = [
            issue
            for issue in gh_json(completed.stdout or "[]", "gh issue list returned invalid JSON")
            if isinstance(issue, dict) and issue.get("title") == title and issue.get("number") not in seen
        ]
        for issue in page:
            seen.add(issue["number"])
        found.extend(page)
        if len(page) < ISSUE_LIST_LIMIT:
            break
        after = max(issue["number"] for issue in page)
    return found



def _jq_page(stdout: str) -> tuple[int, str, str] | None:
    """Read one comment page from ``gh api --jq``.

    jq prints one compact JSON object and ``gh`` adds one newline. ``@json``
    keeps that object on one line, so a newline inside a comment stays inside
    the body. ``json.loads`` ignores the newline ``gh`` added. An empty page
    is None.
    """
    payload = gh_json(stdout or "null", "gh issue comments returned no page count")
    if isinstance(payload, str):
        # ``jq @json`` keeps characters as themselves. A JSON parser that
        # writes ``\uXXXX`` still means the same comment, so decode once more.
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"gh issue comments returned no page count: {error}") from error
    if not isinstance(payload, dict):
        return None
    count = payload.get("count")
    if not isinstance(count, int):
        raise RuntimeError("gh issue comments returned no page count")
    if count == 0:
        return None
    created_at = payload.get("created_at")
    body = payload.get("body")
    if not isinstance(created_at, str) or not created_at or not isinstance(body, str):
        raise RuntimeError("gh issue comments returned no created_at")
    return count, created_at, _comment_text(body)


def _comment_text(body: str) -> str:
    """Return the comment jq printed, including one Windows jq mis-encodes.

    jq 1.7 on the Windows runner takes UTF-8 bytes and prints each byte as
    its own Latin-1 character, then ``@json`` writes those as ``\\u00XX``.
    ``json.loads`` turns that into the wrong characters. Encoding that text
    back through Latin-1 and decoding UTF-8 restores the comment. A body that
    is already the real text, or that is not UTF-8, stays as printed.
    """
    if body.isascii():
        return body
    # Only the mis-encoded form is made of Latin-1 bytes. Real CJK is not.
    if any(ord(char) > 255 for char in body):
        return body
    try:
        restored = body.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return body
    return restored


def latest_issue_comment(repo: str, number: str, gh) -> str:
    """Return the newest comment body, or empty when this issue has none.

    GitHub lists comments oldest-first, at most 100 per page. Comparing the
    newest row of page 1 misses a newer comment once the issue has more than
    100. Each page asks jq for the row count and the last row. A short page
    is the end. The page is one JSON object, so a newline inside a comment
    is not a page boundary.
    """
    newest_body = ""
    newest_at = ""
    for page in range(1, COMMENT_PAGE_LIMIT + 1):
        completed = gh(
            [
                "api",
                "--method",
                "GET",
                "-H",
                "Accept: application/vnd.github+json",
                "-H",
                "X-GitHub-Api-Version: 2022-11-28",
                f"repos/{repo}/issues/{number}/comments?per_page={COMMENT_PAGE}&page={page}",
                "--jq",
                (
                    "[.[] | {created_at, body}] | sort_by(.created_at) | "
                    "{count: length, created_at: (.[length - 1].created_at // \"\"), "
                    "body: (.[length - 1].body // \"\")} | @json"
                ),
            ]
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            raise RuntimeError(f"gh issue comments failed: {detail}")
        page_row = _jq_page(completed.stdout or "")
        if page_row is None:
            break
        count, created_at, body = page_row
        if created_at >= newest_at:
            newest_at = created_at
            newest_body = body
        if count < COMMENT_PAGE:
            break
    return newest_body


def comment_unless_same(repo: str, number: str, body: str, gh, prefix: str) -> str:
    """Comment once. The same body already on the issue is left as it is.

    A different body still comments. Closing and opening are not decided here.
    """
    if latest_issue_comment(repo, number, gh) == body:
        return f"{prefix}:unchanged:{number}"
    completed = gh(["issue", "comment", number, "--repo", repo, "--body", body])
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    return f"{prefix}:{number}"


def open_failure_issue(repo: str, gh=run_gh) -> dict | None:
    matches = list_titled_issues(repo, FAILURE_TITLE, "open", gh)
    return matches[0] if matches else None

def failed_step_names(repo: str, run_id: str, gh=run_gh) -> list[str]:
    completed = gh(
        [
            "api",
            "--method",
            "GET",
            "-H",
            "Accept: application/vnd.github+json",
            "-H",
            "X-GitHub-Api-Version: 2022-11-28",
            f"repos/{repo}/actions/runs/{run_id}/jobs",
            "--jq",
            ".jobs[] | {name, steps: [.steps[] | select(.conclusion == \"failure\") | .name]}",
        ]
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"gh run jobs failed: {detail}")
    if not completed.stdout.strip():
        return []
    names: list[str] = []
    payload = completed.stdout.strip()
    if len(payload.encode("utf-8")) > GH_JSON_MAX_BYTES:
        raise RuntimeError(f"gh run jobs returned invalid JSON: more than {GH_JSON_MAX_BYTES} bytes")
    try:
        jobs = json.loads(payload) if payload.startswith("[") else [json.loads(line) for line in payload.splitlines() if line.strip()]
    except json.JSONDecodeError as error:
        raise RuntimeError(f"gh run jobs returned invalid JSON: {error}") from error
    for job in jobs:
        for step in job.get("steps") or []:
            if step:
                names.append(f"{job.get('name')} / {step}")
    return names


def issue_field(value: object) -> str:
    """Keep one external value inside the Markdown list item that names it.

    A newline or a raw ``<`` from a step name, a ref, a runtime change, or a
    run URL would otherwise start another bullet, heading, or HTML tag.
    ``>`` stays so a runtime version arrow is still the compared text.
    """
    text = str(value or "").replace("\r", " ").replace("\n", " ")
    return text.replace("<", "&lt;")


def failure_body(run_url: str, steps: list[str], workflow: str, event: str, ref: str, sha: str) -> str:
    lines = [
        "Mirror workflow run failed.",
        "",
        f"- Run: {issue_field(run_url)}",
        f"- Workflow: {issue_field(workflow)}",
        f"- Event: {issue_field(event)}",
        f"- Ref: {issue_field(ref)}",
        f"- SHA: {issue_field(sha)}",
        "",
        "Failed steps:",
    ]
    shown = steps or ["(failed step name was not available yet)"]
    lines.extend(f"- {issue_field(step)}" for step in shown)
    return "\n".join(lines) + "\n"


def report_failure(repo: str, run_url: str, body: str, gh=run_gh) -> str:
    existing = open_failure_issue(repo, gh)
    if existing:
        return comment_unless_same(repo, str(existing["number"]), body, gh, "commented")
    completed = gh(["issue", "create", "--repo", repo, "--title", FAILURE_TITLE, "--body", body])
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    return "created:" + (completed.stdout or "").strip()


def reopen_failure(repo: str, number: str, gh=run_gh) -> None:
    completed = gh(
        [
            "issue",
            "reopen",
            number,
            "--repo",
            repo,
            "--comment",
            "Reopened because the mirror workflow failed again.",
        ]
    )
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())


def report_step_failure(repo: str, run_url: str, body: str, gh=run_gh) -> str:
    """Record a failed report or close step without hiding the original run."""
    existing = open_failure_issue(repo, gh)
    if existing:
        return comment_unless_same(repo, str(existing["number"]), body, gh, "commented")
    matches = list_titled_issues(repo, FAILURE_TITLE, "closed", gh)
    if matches:
        number = str(matches[0]["number"])
        reopen_failure(repo, number, gh)
        # The reopen itself already wrote a different comment. The failure body
        # still has to land after it, even when an older comment matches.
        commented = gh(["issue", "comment", number, "--repo", repo, "--body", body])
        if commented.returncode != 0:
            raise RuntimeError((commented.stderr or commented.stdout).strip())
        return f"reopened:{number}"
    created = gh(["issue", "create", "--repo", repo, "--title", FAILURE_TITLE, "--body", body])
    if created.returncode != 0:
        raise RuntimeError((created.stderr or created.stdout).strip())
    return "created:" + (created.stdout or "").strip()


def parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"timestamp has no timezone: {value}")
    return parsed.astimezone(timezone.utc)


SCHEDULE_RUN_PAGE = 20


def previous_scheduled_run(repo: str, current_run_id: str, gh=run_gh) -> dict | None:
    """Return the newest other successful schedule run, including one past the first page.

    `gh run list --limit 20` is one page. A quiet stretch longer than twenty
    scheduled slots used to look like "no previous run", and the absence issue
    stayed closed. Page backward until a different successful schedule run appears.

    A cancelled or failed schedule run did not probe the store. Counting it
    as the previous run made the gap look short, so an open absence issue
    closed after a slot that never checked the catalog.

    The next page asks for runs created strictly before the oldest second on
    this page. `<=` that second returns the same full page when every row
    shares it, so the real earlier run stays on the far side of the cap.
    """
    newest: dict | None = None
    newest_at: datetime | None = None
    before: str | None = None
    for _page in range(20):
        args = [
            "run",
            "list",
            "--repo",
            repo,
            "--workflow",
            "mirror.yml",
            "--event",
            "schedule",
            "--limit",
            str(SCHEDULE_RUN_PAGE),
            "--json",
            "databaseId,createdAt,event,status,conclusion,url",
        ]
        if before:
            args.extend(["--created", f"<={before}"])
        completed = gh(args)
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            raise RuntimeError(f"gh run list failed: {detail}")
        page = gh_json(completed.stdout or "[]", "gh run list returned invalid JSON")
        runs = [
            run
            for run in page
            if run.get("event") == "schedule"
            and str(run.get("databaseId")) != str(current_run_id)
            and run.get("status") == "completed"
            and run.get("conclusion") == "success"
        ]
        for run in runs:
            created = parse_timestamp(str(run.get("createdAt") or ""))
            if newest_at is None or created > newest_at:
                newest = run
                newest_at = created
        if newest is not None or len(page) < SCHEDULE_RUN_PAGE:
            return newest
        oldest = min(parse_timestamp(str(run.get("createdAt") or "")) for run in page)
        # GitHub stores createdAt to the second. An inclusive <= keeps every
        # row from that second, so a full page of one timestamp never moves.
        before = (oldest - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return newest


def open_titled_issue(repo: str, title: str, state: str, gh) -> dict | None:
    matches = list_titled_issues(repo, title, state, gh)
    return matches[0] if matches else None


def open_titled_issues(repo: str, title: str, gh) -> list[dict]:
    return list_titled_issues(repo, title, "open", gh)


def absence_body(run_url: str, previous: dict, current_created_at: str, gap: str) -> str:
    previous_url = str(previous.get("url") or "")
    previous_id = str(previous.get("databaseId") or "")
    previous_at = str(previous.get("createdAt") or "")
    return (
        "The previous scheduled mirror run is older than the absence threshold.\n"
        "\n"
        "GitHub can drop a scheduled slot without creating a workflow run. "
        "A dropped slot does not open Mirror workflow failed.\n"
        "\n"
        f"- Threshold: {issue_field(gap)}\n"
        f"- Previous scheduled run: {issue_field(previous_at)} ({issue_field(previous_id)})\n"
        f"- Previous run URL: {issue_field(previous_url)}\n"
        f"- This run: {issue_field(current_created_at)}\n"
        f"- This run URL: {issue_field(run_url)}\n"
        "\n"
        "A dropped slot is not retried. The next scheduled slot still probes.\n"
    )


def report_schedule_absence(
    repo: str,
    run_url: str,
    current_run_id: str,
    current_created_at: str,
    event_name: str,
    gh=run_gh,
) -> str:
    if event_name != "schedule":
        return "skipped:not-schedule"
    if not current_run_id or not current_created_at:
        return "skipped:missing-run"
    previous = previous_scheduled_run(repo, current_run_id, gh)
    if previous is None:
        return "skipped:no-previous"
    current_at = parse_timestamp(current_created_at)
    previous_at = parse_timestamp(str(previous.get("createdAt") or ""))
    gap = current_at - previous_at
    if gap <= parse_timestamp_gap(ABSENCE_GAP):
        return "ok"
    body = absence_body(run_url, previous, current_created_at, ABSENCE_GAP)
    existing = open_titled_issue(repo, ABSENCE_TITLE, "open", gh)
    if existing:
        return comment_unless_same(repo, str(existing["number"]), body, gh, "commented")
    completed = gh(["issue", "create", "--repo", repo, "--title", ABSENCE_TITLE, "--body", body])
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    return "created:" + (completed.stdout or "").strip()


def runtime_change_body(run_url: str, changes: str, probe_path: str = "probe.json") -> str:
    """Issue text for a runtime that moved while Muse itself did not.

    The existing release stays. This issue only names the versions the probe
    already compared. It does not download or republish that release.
    """
    named = [item.strip() for item in changes.split(";") if item.strip()]
    lines = [
        "The store runtime version changed, and the Muse package version did not.",
        "",
        "The existing release stays. This mirror does not republish the same Muse version for a runtime change.",
        "A newer Muse package still publishes that package's runtime with it.",
        "",
        f"- Run: {issue_field(run_url)}",
        f"- Probe: {issue_field(probe_path)}",
        "",
        "Runtime changes:",
    ]
    shown = named or ["(runtime change text was empty)"]
    lines.extend(f"- {issue_field(item)}" for item in shown)
    return "\n".join(lines) + "\n"


def report_runtime_change(repo: str, run_url: str, changes: str, gh=run_gh, probe_path: str = "probe.json") -> str:
    """Open or comment when a runtime version moved.

    A later probe with the same difference comments on the open issue. It does
    not open another one. An empty change is not handled here: the caller closes
    the open issue when the runtime matches the published release again.
    """
    if not str(changes or "").strip():
        return "none"
    body = runtime_change_body(run_url, changes, probe_path)
    existing = open_titled_issue(repo, RUNTIME_TITLE, "open", gh)
    if existing:
        return comment_unless_same(repo, str(existing["number"]), body, gh, "commented")
    completed = gh(["issue", "create", "--repo", repo, "--title", RUNTIME_TITLE, "--body", body])
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    return "created:" + (completed.stdout or "").strip()


def close_comment(repo: str, number: str, body: str, gh) -> str:
    """Close one issue. The same close note already on it is not written again.

    A recovered absence or runtime stays closed by the next on-time run. GitHub
    still returns that issue from an open search until the close lands, and a
    later run of the same recovery used to append the same note. The failure
    close is not handled here: its note names the successful run, and that run
    changes.
    """
    if not body.endswith("\n"):
        body += "\n"
    if latest_issue_comment(repo, number, gh) == body:
        closed = gh(
            [
                "issue",
                "close",
                number,
                "--repo",
                repo,
                "--reason",
                "completed",
            ]
        )
        if closed.returncode != 0:
            raise RuntimeError((closed.stderr or closed.stdout).strip())
        return "unchanged"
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
            body,
        ]
    )
    if closed.returncode != 0:
        raise RuntimeError((closed.stderr or closed.stdout).strip())
    return "commented"


def close_runtime_change(repo: str, run_url: str, gh=run_gh) -> str:
    """Close the runtime issue once the store matches the published release.

    That match is the next Muse release carrying the new runtime, or the store
    runtime returning to the version already published. No open issue prints
    none. This does not close the failure issue or the absence issue. A close
    note that is already the newest comment is not written again.
    """
    existing = open_titled_issues(repo, RUNTIME_TITLE, gh)
    if not existing:
        return "none"
    numbers: list[str] = []
    for issue in existing:
        number = str(issue["number"])
        close_comment(
            repo,
            number,
            "Closed because the store runtime matches the published release again: "
            + issue_field(run_url) + "\n",
            gh,
        )
        numbers.append(number)
    return "closed:" + ",".join(numbers)


def close_schedule_absence(repo: str, run_url: str, gh=run_gh) -> str:
    """Close every open absence copy once the schedule gap is back in range.

    The close note does not name the run, so a repeat of the same recovery
    would otherwise comment again. The issue is still closed.
    """
    existing = open_titled_issues(repo, ABSENCE_TITLE, gh)
    if not existing:
        return "none"
    numbers: list[str] = []
    for issue in existing:
        number = str(issue["number"])
        close_comment(
            repo,
            number,
            "Closed because the latest scheduled runs are within "
            f"{ABSENCE_GAP} again: " + issue_field(run_url) + "\n",
            gh,
        )
        numbers.append(number)
    return "closed:" + ",".join(numbers)


def parse_timestamp_gap(value: str) -> timedelta:
    amount_text, unit = value.split()
    amount = int(amount_text)
    if unit == "hours":
        return timedelta(hours=amount)
    if unit == "minutes":
        return timedelta(minutes=amount)
    raise ValueError(f"unsupported gap: {value}")


def close_failure(repo: str, run_url: str, gh=run_gh) -> str:
    existing = list_titled_issues(repo, FAILURE_TITLE, "open", gh)
    if not existing:
        return "none"
    numbers: list[str] = []
    for issue in existing:
        number = str(issue["number"])
        comment = gh(
            [
                "issue",
                "comment",
                number,
                "--repo",
                repo,
                "--body",
                "Mirror workflow succeeded again.\n\n- Run: " + issue_field(run_url) + "\n",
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
                "Closed after a successful mirror run: " + issue_field(run_url),
            ]
        )
        if closed.returncode != 0:
            raise RuntimeError((closed.stderr or closed.stdout).strip())
        numbers.append(number)
    return "closed:" + ",".join(numbers)



def scheduled_run_created_at(repo: str, run_id: str, gh=run_gh) -> str:
    completed = gh(
        [
            "run",
            "view",
            run_id,
            "--repo",
            repo,
            "--json",
            "createdAt,event",
        ]
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"gh run view failed: {detail}")
    payload = gh_json(completed.stdout or "{}", "gh run view returned invalid JSON")
    if payload.get("event") != "schedule":
        return ""
    return str(payload.get("createdAt") or "")


def main(argv: list[str] | None = None, gh=run_gh) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("failure", "success", "step-failure"))
    parser.add_argument("--repo", default=os.environ.get("GH_REPO", ""))
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""))
    parser.add_argument("--run-url", default="")
    parser.add_argument("--workflow", default=os.environ.get("GITHUB_WORKFLOW", ""))
    parser.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", ""))
    parser.add_argument("--ref", default=os.environ.get("GITHUB_REF", ""))
    parser.add_argument("--sha", default=os.environ.get("GITHUB_SHA", ""))
    parser.add_argument("--created-at", default=os.environ.get("MIRROR_RUN_CREATED_AT", ""))
    parser.add_argument("--runtime-changes", default=os.environ.get("MIRROR_RUNTIME_CHANGES", ""))
    parser.add_argument("--probe", default=os.environ.get("MIRROR_PROBE_PATH", "probe.json"))
    args = parser.parse_args(argv)
    if not args.repo:
        raise RuntimeError("GH_REPO is required")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    run_url = args.run_url or f"{server}/{args.repo}/actions/runs/{args.run_id}"
    if args.action == "success":
        print(close_failure(args.repo, run_url, gh))
        if str(args.runtime_changes or "").strip():
            runtime = report_runtime_change(args.repo, run_url, args.runtime_changes, gh, args.probe)
        else:
            runtime = close_runtime_change(args.repo, run_url, gh)
        print(f"runtime:{runtime}")
        if args.event == "schedule":
            created_at = args.created_at or os.environ.get("MIRROR_RUN_CREATED_AT", "")
            if not created_at and args.run_id:
                created_at = scheduled_run_created_at(args.repo, args.run_id, gh)
            absence = report_schedule_absence(
                args.repo,
                run_url,
                args.run_id,
                created_at,
                args.event,
                gh,
            )
            print(f"absence:{absence}")
            if absence == "ok":
                print(f"absence-close:{close_schedule_absence(args.repo, run_url, gh)}")
            else:
                print("absence-close:skipped")
        return 0
    steps = failed_step_names(args.repo, args.run_id, gh) if args.run_id else []
    body = failure_body(run_url, steps, args.workflow, args.event, args.ref, args.sha)
    if args.action == "step-failure":
        print(report_step_failure(args.repo, run_url, body, gh))
        return 0
    print(report_failure(args.repo, run_url, body, gh))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"report_workflow.py failed: {error}", file=sys.stderr)
        raise SystemExit(1)
