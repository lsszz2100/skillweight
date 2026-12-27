# Release history

## 2026-12-27 — v0.2.0

- Baseline snapshots: `--save-baseline FILE` writes a compact JSON snapshot of a scan
  (`tool`, `baseline_format: 1`, summary totals, per-skill weights and findings).
- `--baseline FILE` compares a fresh scan with that snapshot and adds a `Baseline` block to
  the text report (and a `baseline` object to `--json`): startup metadata, body tokens, skill
  count, errors and warnings before → after, skills added or removed, per-skill weight
  changes, and new or resolved findings.
- `--max-growth N` turns the comparison into a CI gate: the run exits 1 when startup metadata
  grew by more than N tokens (0 means any growth fails). Without it, growth is reported only.
- `--baseline` and `--save-baseline` may name the same file: compare against the old snapshot,
  then overwrite it with the new one. Missing, unreadable, malformed or foreign baseline files
  exit 2 with a message and no partial comparison.
- 23 new tests (96 total).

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
