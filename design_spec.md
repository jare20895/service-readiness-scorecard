# Design Spec: service-readiness-scorecard

## Goal
Build a Python CLI that scores whether a service is production-ready based on health checks, docs, logging, config, and release metadata.

## V1 Scope
- Read one config file and repo metadata
- Score readiness dimensions
- Emit markdown summary and JSON

## Non-Goals
- No monitoring dashboard
- No fleet registry

## As built (2026-11-24)
- The "one config file" is an optional JSON policy (`--policy`) that replaces term lists for `health`, `logging`, and `config`; `docs` and `release` ignore it (see issues.md).
- "Repo metadata" is file names and the text of every file in the folder, except the `.git` folder and symlinks that point outside it.
- Markdown is the default output; `--format json` emits the same records.
