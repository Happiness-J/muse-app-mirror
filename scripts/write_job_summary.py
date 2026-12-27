#!/usr/bin/env python3
"""Write the mirror job summary from probe outputs.

The probe values come from the Microsoft Store. The workflow used to paste
them into a double-quoted PowerShell here-string, so a value containing
``$(...)`` ran as code. This script writes the same seven lines as text.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SUMMARY_FIELDS = (
    ("should_release", "MIRROR_SHOULD_RELEASE"),
    ("version", "MIRROR_VERSION"),
    ("release_tag", "MIRROR_RELEASE_TAG"),
    ("package", "MIRROR_PACKAGE"),
    ("skip_reason", "MIRROR_SKIP_REASON"),
    ("runtime_changed", "MIRROR_RUNTIME_CHANGED"),
    ("runtime_changes", "MIRROR_SUMMARY_RUNTIME_CHANGES"),
)


def summary_line(value: str) -> str:
    """One summary value that cannot open a new row or a table cell."""
    text = str(value or "").replace("\r", " ").replace("\n", " ")
    text = text.replace("\\", "\\\\").replace("|", "\\|")
    return text.replace("- ", "-\u00a0").replace("* ", "*\u00a0")


def render_job_summary(values: dict[str, str]) -> str:
    """The seven probe rows the mirror job used to write."""
    lines = ["### Muse App Mirror"]
    for label, _env_name in SUMMARY_FIELDS:
        lines.append(f"- {label}: {summary_line(values.get(label, ''))}")
    return "\n".join(lines) + "\n"


def values_from_environ(environ: dict[str, str] | None = None) -> dict[str, str]:
    source = os.environ if environ is None else environ
    return {label: str(source.get(env_name, "")) for label, env_name in SUMMARY_FIELDS}


def write_job_summary(values: dict[str, str], path: str | Path | None = None) -> str:
    """Append the summary. An empty path prints it and writes nothing."""
    text = render_job_summary(values)
    if path is None or str(path) == "":
        sys.stdout.write(text)
        return text
    destination = Path(path)
    with destination.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return text


def main(argv: list[str] | None = None) -> int:
    del argv
    write_job_summary(values_from_environ(), os.environ.get("GITHUB_STEP_SUMMARY", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
