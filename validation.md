# Validation

Run from the project folder on Linux with Python 3.12, ruff 0.5, and a fresh virtualenv for the install check.

> Note: the Python 3.12 / ruff 0.5 versions above describe the original runs and are now stale. The latest re-run is recorded under "Fourth pass" at the end of this file (2026-12-03: Python 3.13.18, ruff 0.17.6, pip 26.2.2).

## Commands Run

```bash
python -m unittest discover -s tests
ruff check src tests
service-readiness-scorecard examples/sample-service > examples/expected-markdown.md
service-readiness-scorecard examples/sample-service --format json > examples/expected-json.json
pip install .   # in a fresh virtualenv, then the installed command on the same inputs, diffed against the goldens
```

## Output Produced

- `python -m unittest discover -s tests`: `Ran 9 tests ... OK`. Covers: a term matching only as a whole word (`ready` does not match `already`); case-insensitive matching at word edges; default policy; an override replacing only the named category; each kind of malformed policy refused with its reason; the CLI exiting 2 on a bad policy; a repository with `already` in its text failing health; the missing-docs and happy-path cases from the original tests.
- `ruff check src tests`: `All checks passed!`
- The sample service scores 6 of 6 in both formats: docs, health (`health()` and `ready`), logging (`import logging`), config (`.env.example`), and release (`CHANGELOG.md` and a CI workflow).
- The installed command matched both goldens.

## Bugs found during validation

- **A health term matched inside another word.** A README saying "The cache is already warm." passed the health check, because `ready` is a substring of `already`. Terms now match as whole words. A test covers it.
- **A malformed policy crashed.** A policy file without a `categories` key raised a `KeyError` and a traceback. Policies are now validated; a bad one exits 2 with a message. Tests cover each kind of malformed input.
- **The text match was case-sensitive when called on its own.** The function now lowercases its input, so it is correct without the caller's help. A test covers it.
- **Lint findings:** import ordering and an f-string with no placeholders. Fixed with ruff.

## Why the output is correct

- The sample's `health()` function and `{"ready": True}` contain whole words `health` and `ready`, so health passes for the right reason.
- The sample has `import logging`, so logging passes.
- The release category gets 2 points because the sample has `CHANGELOG.md` and a file under `.github/workflows`.

## Not Verified

- Repositories other than the sample. The sample is the only example; it is not a real service.
- Behaviour on Windows and macOS.

## Second pass: remediation, category independence, second fixture

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
ruff check src tests && ruff format --check src tests
service-readiness-scorecard examples/partial-service
```

- `python3 -m unittest discover -s tests`: `Ran 14 tests ... OK`. New tests: removing each of `README.md`, `.env.example`, `CHANGELOG.md`, `.github` from a copy of the sample lowers only its own category; removing `app.py` lowers only logging (health still passes from the README, the known issue); every finding has a non-empty fix; Markdown prints `- missing CHANGELOG.md` followed by `  - Fix: Add a CHANGELOG.md ...`; the CLI output matches all five goldens.
- `ruff check .` (including `examples/`): `All checks passed!`; `ruff format --check .`: all files formatted. `ruff check .` first flagged `LOG015` (an `info()` call on the root logger) in `examples/sample-service/app.py`; the sample now uses `logging.getLogger(__name__)`, and still scores 6/6.
- `examples/partial-service` scores `Overall score: **2/6**` (docs pass; health, logging, config fail; release 1/2 with `missing CI workflow`). With `--policy examples/partial-service-policy.json` (`healthz` as a health term) it scores `3/6`.
- `examples/expected-json.json` was regenerated: each category now has `"remediation": []`. `examples/expected-markdown.md` is unchanged (6/6, no findings).

## Third pass: documentation check (2026-11-24)

Run on Linux with Python 3.13.18, ruff 0.16.9 (`/root/.local/bin/ruff`), and a fresh virtualenv. Docs and metadata only; no code or output changed.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m unittest discover -s tests
ruff check . && ruff format --check .
```

- `pip install -e ".[dev]"` now installs ruff (the `dev` extra was missing from `pyproject.toml` before this pass, so pip warned and skipped it).
- `Ran 14 tests ... OK`; `ruff check .`: `All checks passed!`; `ruff format --check .`: all files formatted.
- The installed command matched all five goldens.
- Confirmed by running the tool: `README.md`, `CHANGELOG.md`, and `.env.example` in subfolders pass, and a `.github/workflows` file under a subfolder passes; a policy overriding `docs` and `release` has no effect while a `config` override does; a fresh `git init` folder with only a README passes `health` (`.git/hooks/pre-rebase.sample` contains `ready`). The README now says so, and the last two are open in issues.md.

## Fourth pass: pre-release bug fixes (2026-12-03)

Run on Linux with Python 3.13.18, ruff 0.17.6 and pip 26.2.2, in a scratch copy of the project with a fresh virtualenv, using the release test command:

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -q -e ".[dev]" && python -m unittest discover -s tests && ruff check src tests
ruff check . && ruff format --check .
pip install .   # in a second fresh virtualenv, then the installed command diffed against all five goldens
```

- `python -m unittest discover -s tests`: `Ran 20 tests ... OK` (14 before this pass).
- `ruff check src tests` and `ruff check .`: `All checks passed!`; `ruff format --check .`: `23 files already formatted`.
- The installed command matched all five goldens byte for byte. No golden changed: none of the examples has a `.git` folder, a symlink or a docs/release policy override.

Bugs reproduced and fixed, each with a regression test:

- **A fresh `git init` folder passed `health`.** A folder holding only a README scored health 1/1, because the walk read `.git/hooks/pre-rebase.sample`, which contains `ready`. The walk now skips `.git`. Test: a `.git/hooks` file with `ready` and `import logging` passes neither health nor logging.
- **The CI check looked at absolute paths.** Scoring a folder at `.../.github/workflows/svc` that held only a `CHANGELOG.md` gave release 2/2, because the path test ran on the absolute path. It now runs on paths relative to the scored folder. Tests: a workflows folder above the root does not count; a nested `svc/.github/workflows/ci.yml` still does.
- **Policy overrides for `docs` and `release` were accepted and silently ignored.** A policy setting `docs` to `["index.md"]` exited 0 and still demanded `README.md`. Such a policy is now rejected with exit code 2 (`category docs cannot be overridden; only health, logging, and config use the policy`), and the unknown-category message lists only `health, logging, config`. Tests: library and CLI.
- **An empty term list was accepted and made a category impossible to pass.** `{"categories": {"health": []}}` exited 0 with health always failing. Empty lists are now rejected with exit code 2. Tests: `health` and `config`.
- **A file symlink pointing outside the folder was read.** A symlink to `/etc/hostname` inside the scored folder was opened and searched, contrary to the "one local folder" boundary. Such symlinks are now skipped; symlinks to files inside the folder are still read, and directory symlinks are not followed (Python's `rglob` already did not follow them; the walk now uses `os.walk(followlinks=False)` so this holds on every supported Python). Test: an outside file and directory with `ready` do not pass health; an inside symlink still counts.
- **Memory grew with the whole folder.** Every file was read into one lowercased text blob, lowercased again per category. A generated folder with a README and 2,000 JavaScript files (204 MB under `node_modules`) peaked at 624 MB. Files are now read and searched one at a time, and reading stops once both a health and a logging term have been found; matching is unchanged (the old blob joined files with a newline, which is already a word edge). Test: health and logging terms in separate files, after other files, still match.

Measured after the fix on a 4-core Intel Xeon 2.30 GHz Linux container (ad hoc, not a suite in the repository):

- The 204 MB generated folder, three runs: 16.5 s, 20.7 s and 16.9 s, peak 19 MB each. Nothing matches, so every file is still read; skipping vendored folders remains on the backlog.
- A website checkout of about 33,000 files and 865 MB (including `node_modules` and `.git`): 1.1 s, peak 64 MB, because both terms are found early and the walk stops reading.

Still open: see issues.md (term matches anywhere in the text, generic fix sentences, name-only config check, vendored folders read in full).
