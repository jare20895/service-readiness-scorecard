"""Core readiness scoring logic."""

from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_POLICY = {
    "categories": {
        "docs": ["README.md"],
        "health": ["health", "ready", "readiness"],
        "logging": ["structlog", "logging", "logger"],
        "config": [".env.example", "config.example.json", "config.example.yaml"],
        "release": ["CHANGELOG.md", ".github/workflows"],
    }
}


@dataclass(frozen=True)
class CategoryScore:
    name: str
    score: int
    max_score: int
    findings: list[str]
    remediation: list[str] = field(default_factory=list)


REMEDIATION = {
    "missing README.md": (
        "Add a README.md at the repository root that says what the service does, "
        "how to run it, and who owns it."
    ),
    "no health/readiness indicator found": (
        "Expose a health or readiness check (for example a /health or /ready "
        "endpoint) and name it with one of the health policy terms."
    ),
    "no logging indicator found": (
        "Configure a logger (for example Python's logging module or structlog) "
        "and log startup, requests, and errors."
    ),
    "no config example artifact found": (
        "Commit a config example such as .env.example listing every setting the "
        "service reads, with safe placeholder values."
    ),
    "missing CHANGELOG.md": (
        "Add a CHANGELOG.md and record each release with its version and changes."
    ),
    "missing CI workflow": (
        "Add a CI workflow under .github/workflows that runs the tests on every push."
    ),
}


def remediation_for(findings: list[str]) -> list[str]:
    """Return one concrete fix per finding, in the same order."""
    return [REMEDIATION[finding] for finding in findings]


class PolicyError(ValueError):
    pass


# Categories whose checks are fixed in code; a policy may not override them.
FIXED_CATEGORIES = ("docs", "release")

# Categories a policy may override.
POLICY_CATEGORIES = tuple(
    name for name in DEFAULT_POLICY["categories"] if name not in FIXED_CATEGORIES
)

# Directories never read: Git's internal data (sample hooks contain "ready").
SKIPPED_DIRS = frozenset({".git"})


def load_policy(path: Path | None) -> dict:
    """Return the default policy, overridden by any categories the file sets. Malformed files raise PolicyError."""
    policy = copy.deepcopy(DEFAULT_POLICY)
    if path is None:
        return policy
    try:
        override = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PolicyError(f"cannot read policy {path}: {exc}") from exc
    if not isinstance(override, dict) or not isinstance(
        override.get("categories", {}), dict
    ):
        raise PolicyError("policy must be a JSON object whose categories is an object")
    for name, terms in override.get("categories", {}).items():
        if name not in DEFAULT_POLICY["categories"]:
            raise PolicyError(
                f"unknown category {name!r}; expected one of {', '.join(POLICY_CATEGORIES)}"
            )
        if name in FIXED_CATEGORIES:
            raise PolicyError(
                f"category {name} cannot be overridden; only health, logging, "
                "and config use the policy"
            )
        if (
            not isinstance(terms, list)
            or not terms
            or not all(isinstance(t, str) and t for t in terms)
        ):
            raise PolicyError(
                f"category {name} must be a non-empty list of non-empty strings"
            )
        policy["categories"][name] = terms
    return policy


def mentions(blob: str, terms: list[str]) -> bool:
    """True when any term appears as a whole word or path segment, so `ready` does not match `already`."""
    text = blob.lower()
    return any(
        re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text)
        for term in terms
    )


def iter_files(root: Path) -> list[Path]:
    """Regular files under root, sorted. Skips `.git`, does not follow directory
    symlinks, and skips file symlinks that point outside root."""
    root = root.resolve()
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIPPED_DIRS]
        for filename in filenames:
            path = Path(dirpath) / filename
            if not path.is_file():
                continue
            if path.is_symlink() and not path.resolve().is_relative_to(root):
                continue
            found.append(path)
    return sorted(found)


def score_repo(root: Path, policy: dict) -> list[CategoryScore]:
    root = root.resolve()
    files = iter_files(root)
    names = {path.name for path in files}
    rel_paths = [path.relative_to(root).as_posix() for path in files]
    health_terms = policy["categories"]["health"]
    logging_terms = policy["categories"]["logging"]

    # Search one file at a time so memory stays bounded by the largest file.
    found_health = found_logging = False
    for path in files:
        if found_health and found_logging:
            break
        try:
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        found_health = found_health or mentions(text, health_terms)
        found_logging = found_logging or mentions(text, logging_terms)

    results: list[CategoryScore] = []

    docs_findings = [] if "README.md" in names else ["missing README.md"]
    results.append(
        CategoryScore(
            "docs",
            1 if not docs_findings else 0,
            1,
            docs_findings,
            remediation_for(docs_findings),
        )
    )

    health_findings = [] if found_health else ["no health/readiness indicator found"]
    results.append(
        CategoryScore(
            "health",
            1 if not health_findings else 0,
            1,
            health_findings,
            remediation_for(health_findings),
        )
    )

    logging_findings = [] if found_logging else ["no logging indicator found"]
    results.append(
        CategoryScore(
            "logging",
            1 if not logging_findings else 0,
            1,
            logging_findings,
            remediation_for(logging_findings),
        )
    )

    config_markers = policy["categories"]["config"]
    config_findings = (
        []
        if any(marker in names for marker in config_markers)
        else ["no config example artifact found"]
    )
    results.append(
        CategoryScore(
            "config",
            1 if not config_findings else 0,
            1,
            config_findings,
            remediation_for(config_findings),
        )
    )

    release_findings: list[str] = []
    if "CHANGELOG.md" not in names:
        release_findings.append("missing CHANGELOG.md")
    # Relative paths, so folders above the repository root cannot satisfy this.
    if not any(".github/workflows" in rel for rel in rel_paths):
        release_findings.append("missing CI workflow")
    results.append(
        CategoryScore(
            "release",
            2 - len(release_findings),
            2,
            release_findings,
            remediation_for(release_findings),
        )
    )

    return results
