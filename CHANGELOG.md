# Release history

## 2026-12-24 — v0.1.0

- First public release: scan a folder for `SKILL.md` files, validate frontmatter against the Agent
  Skills specification, and report context weight per level.
- Startup metadata estimate (name + description for every installed skill) against a token budget
  and an optional context window share.
- Body size estimate in lines and tokens with the 500-line / 5,000-token recommendations.
- Description overlap check (Jaccard on word sets, `--overlap`, default 0.45) to surface skills that
  compete for the same prompts.
- Reference checks for `scripts/`, `references/` and `assets/` (missing files, references deeper
  than one level).
- Zero runtime dependencies, one file, Python 3.9+. Minimal frontmatter parser handles quoted
  values, comments, block scalars, `metadata` maps and simple lists without a YAML library.
- `--budget`, `--context-window`, `--overlap`, `--strict`, `--json`, `--color`, `--version`.
- Three bundled example skills (one intentional overlap) and 73 unit and end-to-end tests.
- Documentation in English, Korean, Japanese and Simplified Chinese.
