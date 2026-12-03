# service-readiness-scorecard

`service-readiness-scorecard` scores a local service repository against a small production-readiness rubric: documentation, a health or readiness indicator, logging, a config example, and release metadata. It reads the files in the repository and reports which checks pass and what is missing. It does not run the service or contact anything.

## Safe Public Boundary

Reads file names and text from one local folder, and writes a report to stdout. It does not start the service, read environment variables, or make network requests. The report names missing files and terms, not file contents. The text search reads every file in the folder except the `.git` folder; it does not follow directory symlinks, and it skips file symlinks that point outside the folder. Point it only at folders you are willing to scan.

## Install

```bash
pip install .
# or, for development
pip install -e ".[dev]"
```

Requires Python 3.10 or later. No runtime dependencies. The `dev` extra installs ruff; the tests use the standard library's `unittest`.

## Usage

```bash
service-readiness-scorecard path/to/repo
service-readiness-scorecard path/to/repo --format json
service-readiness-scorecard path/to/repo --policy policy.json
```

Demo, from the project folder:

```bash
service-readiness-scorecard examples/sample-service                 # examples/expected-markdown.md
service-readiness-scorecard examples/sample-service --format json   # examples/expected-json.json
service-readiness-scorecard examples/partial-service                # examples/partial-expected-markdown.md (2/6)
service-readiness-scorecard examples/partial-service --policy examples/partial-service-policy.json  # 3/6
```

`examples/partial-service` is a half-ready service: it has a README and a changelog, serves `/healthz`, but has no logging, config example, or CI. With the default policy `healthz` is not a whole-word match for `health`, so health fails; the sample policy adds `healthz` and health passes.

## What is scored

Each category is worth one point, except `release`, which is worth two. The total is 6.

| Category | Passes when | Points |
| --- | --- | --- |
| `docs` | A file named `README.md` exists anywhere in the folder tree. | 1 |
| `health` | A term from the policy (default `health`, `ready`, `readiness`) appears as a whole word in any file. | 1 |
| `logging` | A term from the policy (default `structlog`, `logging`, `logger`) appears as a whole word in any file. | 1 |
| `config` | A config example file exists by name anywhere in the folder tree: `.env.example`, `config.example.json`, or `config.example.yaml`. | 1 |
| `release` | A file named `CHANGELOG.md` exists anywhere in the folder tree (1 point), and some file's path inside the folder contains `.github/workflows`, not only at the top (1 point). | 2 |

A failing category lists its finding, for example `missing CHANGELOG.md` or `no logging indicator found`, followed by a one-sentence fix (`Fix: Add a CHANGELOG.md and record each release ...`). In JSON each category has a `remediation` list with one fix per finding, in the same order. File-name checks match the exact name at any depth, so a `README.md` in a subfolder (for example `docs/README.md`) passes `docs`. Term searches cover every file in the folder except the `.git` folder, so Git's sample hooks (which contain the word `ready`) cannot pass `health`. Paths are taken relative to the folder you score, so a `.github/workflows` folder above it does not count. Each category is scored on its own, so a missing file lowers only its own category (tested by removing each artifact from the sample in turn).

## Policy

A policy file overrides the terms for some categories. The file is a JSON object with a `categories` object. Each category you name must be `health`, `logging`, or `config`, and must be a non-empty list of non-empty strings. Categories you do not name keep their defaults.

Only `health`, `logging`, and `config` use the policy: `health` and `logging` search for its terms, and `config` looks for its file names. The `docs` and `release` checks are fixed in code (`README.md`, `CHANGELOG.md`, `.github/workflows`), so a policy that names either of them is rejected with exit code 2 rather than silently ignored.

```json
{"categories": {"health": ["healthz", "readyz"]}}
```

A malformed policy (unknown or fixed category, empty list, empty term, invalid JSON) stops the run with exit code 2 and a message that names the problem.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The repository was scored and the report was printed. Failing categories do not change the exit code. |
| 2 | The repository path is not a directory, or the policy is malformed. |

## Limits

- Presence and term checks only. A README that exists but is empty passes `docs`.
- A health term found anywhere in the text counts, including in a comment or a document about something else.
- A policy can change only `health`, `logging`, and `config`.
- Vendored and generated folders (`node_modules`, `.venv`, `dist`) are read like any other, so a large dependency folder makes a run slow.
- The `config` check looks at file names, not at what the example contains.
- Fixes are generic sentences per finding; they do not look at the repository's language or framework.

## Non-goals

- Running the service, calling its health endpoint, or reading live environment variables.
- Scoring the code's quality, tests, or security.

## Architecture

The tool has one internal model: a list of `CategoryScore(name, score, max_score, findings, remediation)` records, built in `core.score_repo`.

1. `load_policy` starts from `DEFAULT_POLICY` and replaces the term list of any category the policy file names, after validating it (only `health`, `logging`, and `config` may be named).
2. `score_repo` walks the folder once (`iter_files`, sorted for determinism, skipping `.git` and symlinks that leave the folder) and builds the set of file names and the list of paths relative to the folder. It then reads files one at a time, lowercased, and stops reading once both a health and a logging term have been found.
3. Each category is a separate check against one of those views: `docs`, `config`, and `release` look at file names or paths (`config` uses the policy's names; `docs` and `release` use fixed names); `health` and `logging` search each file's text for whole-word policy terms (`mentions`). Checks never read each other's results, which is why a missing artifact lowers only its own category.
4. Each finding string is mapped to a fixed fix sentence (`REMEDIATION`), so findings and fixes stay in lockstep.
5. `cli` renders the records as Markdown or dumps them as JSON. Nothing else is computed in the CLI.

Limits of the model: the result records only whether a term was found, not in which file, so the tool cannot say where a health term was found or ignore comments and docs; a category is a fixed check in code, so a policy can change the terms for `health`, `logging`, and `config` but cannot change `docs` or `release`, add categories, or change points; files are read one at a time, so memory stays small, but a repository with no match reads every file, so very large repositories are slow.

## Roadmap

First improvements after v1, in order (tracked in [backlog.md](backlog.md)):

1. Restrict health and logging matches to source and configuration files, and record which file matched.
2. Check that a config example lists the environment variables the code reads.
3. Skip vendored and generated folders (`node_modules`, `.venv`, `dist`) when walking the repository.
4. Let a policy mark a category as not applicable so it is excluded from the total.

## Development

```bash
pip install -e ".[dev]"
python -m unittest discover -s tests
ruff check src tests
```

See [validation.md](validation.md) for the executed evidence, [issues.md](issues.md) for known defects, and [backlog.md](backlog.md) for planned work.
