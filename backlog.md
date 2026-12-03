# Backlog

- [x] Add a remediation sentence to each finding.
- [ ] Check that a config example lists the variables the code reads.
- [ ] Restrict health and logging matches to source files and configuration.
- [x] Skip `.git` when walking the repository (a fresh `git init` folder passed health from Git's sample hooks).
- [ ] Skip vendored and generated folders (`node_modules`, `.venv`, `dist`) when walking the repository (see issues.md).
- [ ] Let a policy mark a category as not applicable.
- [x] Reject policy overrides for `docs` and `release` with exit code 2 (they were accepted and silently ignored).
- [ ] Make `docs` and `release` configurable by policy.
- [ ] Publish and tag `v0.1.0` (deferred until the repository is published).
