# Release history

## 2026-12-31 — v0.4.0

- `--sarif FILE`: write a SARIF 2.1.0 log for GitHub code scanning — one result per finding with
  its rule id (`E010`, `W052`, …), level (`error` / `warning`), message and the `SKILL.md` path
  (relative to the working directory when the file sits under it). The rules block lists only the
  codes a scan reported, each with a short description and a link to the check table.
- `--sarif -` prints the log to stdout instead of the text report and cannot be combined with
  `--json` (exit 2). `--json` and `--sarif FILE` work together. Scan-wide findings with no single
  file (`W060` budget) are reported without a location. An unwritable `--sarif` path exits 2
  without printing a report.
- 9 new tests (117 total).

## 2026-12-29 — v0.3.0

- Reference weight (level 3): the table now has a `Refs` column and the summary line a
  `references (on demand)` total — the estimated tokens of the text files a skill references
  under `scripts/`, `references/` and `assets/`. The same numbers are in `--json` as
  `reference_tokens` per skill and `summary.reference_tokens`; binary referenced files are skipped.
- `W055` duplicate body: two skills whose SKILL.md bodies share at least 60% of their word set
  (both with 25+ distinct words) are flagged — copy-pasted instructions should share a reference.
- `W056` unreferenced file: a file shipped under `scripts/`, `references/` or `assets/` that the
  body never mentions is flagged. Wildcard mentions such as `scripts/*.py` and a bare folder
  mention like `scripts/` count as references.
- `--ignore GLOB` (repeatable): skip skills whose directory name or path matches the glob.
- 12 new tests (108 total).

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
