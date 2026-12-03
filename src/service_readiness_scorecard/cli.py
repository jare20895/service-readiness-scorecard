"""CLI for service readiness scoring."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import PolicyError, load_policy, score_repo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="service-readiness-scorecard",
        description="Score a local repo against a small readiness rubric.",
    )
    parser.add_argument("repo", help="Path to the service repository to score.")
    parser.add_argument("--policy", help="Optional JSON policy override.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    return parser


def render_markdown(results: list) -> str:
    total = sum(item.score for item in results)
    max_total = sum(item.max_score for item in results)
    lines = [
        "# Service Readiness Scorecard",
        "",
        f"Overall score: **{total}/{max_total}**",
        "",
    ]
    for item in results:
        lines.append(f"## {item.name}")
        lines.append(f"Score: {item.score}/{item.max_score}")
        if item.findings:
            for finding, fix in zip(item.findings, item.remediation):
                lines.append(f"- {finding}")
                lines.append(f"  - Fix: {fix}")
        else:
            lines.append("- pass")
        lines.append("")
    return "\n".join(lines).strip()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.repo).resolve()
    if not root.exists() or not root.is_dir():
        parser.error(f"repo must be an existing directory: {root}")

    try:
        policy = load_policy(Path(args.policy) if args.policy else None)
    except PolicyError as exc:
        parser.error(str(exc))
    results = score_repo(root, policy)
    output = (
        json.dumps([item.__dict__ for item in results], indent=2)
        if args.format == "json"
        else render_markdown(results)
    )
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
