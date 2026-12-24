# Security

`skillweight` reads `SKILL.md` files and the files they reference under the directories you pass
it. It makes no network calls, runs no commands embedded in a skill, and executes nothing it
finds.

- The frontmatter parser is a small string parser for a subset of YAML. It does not import a YAML
  library and does not evaluate expressions.
- Skill bodies are only read as text for token estimation and reference checks.
- Scanning a directory opens files under it; point it at directories you are comfortable reading.
- Output may include frontmatter fields such as `description` verbatim. Review a `--json` report
  before sharing it if your skills contain internal names.
- Please report potential vulnerabilities privately through the repository's GitHub security
  reporting feature, if enabled, or open an issue without live credentials or personal data.

This tool checks format and context weight only. It does not judge whether a skill is safe to
install.
