# Issues

- [ ] A health or logging term found in any file counts, so a comment or an unrelated document can pass a category.
- [ ] Fix sentences are generic; they do not adapt to the repository's language or framework.
- [ ] `config` checks file names only, not the contents of the example.
- [ ] Vendored and generated folders (`node_modules`, `.venv`, `dist`) are read like any other folder. Memory stays small because files are read one at a time, but a large dependency folder with no matching term is read in full and takes seconds (about 16 s for 204 MB in our test). Tracked in backlog.md.
