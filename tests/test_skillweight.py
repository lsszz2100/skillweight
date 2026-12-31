"""Unit and end-to-end tests for skillweight (stdlib unittest only)."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import skillweight as sw  # noqa: E402

GOOD_DESC = (
    "Turn a folder of notes into a weekly report. Use when the user asks for a weekly "
    "report or a progress summary."
)


def make_skill(base: Path, dirname: str, frontmatter: str = None, body: str = "# Steps\n\n1. Do the thing.\n", extras=None):
    skill_dir = base / dirname
    skill_dir.mkdir(parents=True, exist_ok=True)
    if frontmatter is None:
        frontmatter = "name: %s\ndescription: %s\n" % (dirname, GOOD_DESC)
    text = "---\n" + frontmatter + "---\n\n" + body
    (skill_dir / "SKILL.md").write_text(text, encoding="utf-8")
    for rel, content in (extras or {}).items():
        target = skill_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return skill_dir


def codes(skill):
    return [f.code for f in skill.findings]


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = sw.main(argv)
    return code, out.getvalue(), err.getvalue()


class TokenEstimateTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(sw.estimate_tokens(""), 0)

    def test_english_about_four_chars_per_token(self):
        self.assertEqual(sw.estimate_tokens("abcd"), 1)
        self.assertEqual(sw.estimate_tokens("a" * 40), 10)

    def test_korean_one_char_per_token(self):
        self.assertEqual(sw.estimate_tokens("한글"), 2)
        self.assertEqual(sw.estimate_tokens("가" * 30), 30)

    def test_whitespace_ignored(self):
        self.assertEqual(sw.estimate_tokens("a b c d"), 1)

    def test_mixed(self):
        self.assertEqual(sw.estimate_tokens("한글 abcdefgh"), 4)


class FrontmatterTests(unittest.TestCase):
    def test_missing(self):
        fm, body, err = sw.split_frontmatter("# Title\n")
        self.assertIsNone(fm)
        self.assertEqual(err, "missing")
        self.assertEqual(body, ["# Title"])

    def test_unclosed(self):
        fm, body, err = sw.split_frontmatter("---\nname: x\n")
        self.assertIsNone(fm)
        self.assertEqual(err, "unclosed")

    def test_ok(self):
        fm, body, err = sw.split_frontmatter("---\nname: x\n---\n\nhello\n")
        self.assertIsNone(err)
        self.assertEqual(fm, ["name: x"])
        self.assertEqual(body, ["", "hello"])

    def test_bom_and_leading_blank(self):
        fm, body, err = sw.split_frontmatter("\ufeff\n---\nname: x\n---\nbody")
        self.assertIsNone(err)
        self.assertEqual(fm, ["name: x"])

    def test_scalar_comment_and_quotes(self):
        data, errors = sw.parse_frontmatter(
            ["name: \"my-skill\" # trailing", "license: 'MIT'", "compatibility: Needs git"]
        )
        self.assertEqual(errors, [])
        self.assertEqual(data["name"], "my-skill")
        self.assertEqual(data["license"], "MIT")
        self.assertEqual(data["compatibility"], "Needs git")

    def test_plain_value_comment_trimmed(self):
        # YAML: " #" starts a comment in a plain scalar; quote a value to keep the hash.
        data, errors = sw.parse_frontmatter(["name: my-skill", "description: uses issue #42 formatting"])
        self.assertEqual(errors, [])
        self.assertEqual(data["description"], "uses issue")
        data, _ = sw.parse_frontmatter(['description: "uses issue #42 formatting"'])
        self.assertEqual(data["description"], "uses issue #42 formatting")

    def test_block_literal(self):
        data, errors = sw.parse_frontmatter(
            ["description: |", "  line one", "  line two", "", "name: my-skill"]
        )
        self.assertEqual(errors, [])
        self.assertEqual(data["description"], "line one\nline two")
        self.assertEqual(data["name"], "my-skill")

    def test_block_folded_chomp(self):
        data, errors = sw.parse_frontmatter(
            ["description: >-", "  one", "  two", "", "  three", "name: my-skill"]
        )
        self.assertEqual(errors, [])
        self.assertEqual(data["description"], "one two\nthree")

    def test_metadata_map(self):
        data, errors = sw.parse_frontmatter(
            ["name: my-skill", "metadata:", "  author: example", "  version: \"1.0\""]
        )
        self.assertEqual(errors, [])
        self.assertEqual(data["metadata"], {"author": "example", "version": "1.0"})

    def test_unknown_nested_list(self):
        data, errors = sw.parse_frontmatter(["name: my-skill", "tags:", "  - a", "  - b"])
        self.assertEqual(errors, [])
        self.assertEqual(data["tags"], ["a", "b"])

    def test_syntax_error_no_colon(self):
        data, errors = sw.parse_frontmatter(["name: my-skill", "just some text"])
        self.assertEqual(len(errors), 1)
        self.assertIn("expected 'key: value'", errors[0])

    def test_syntax_error_indentation(self):
        data, errors = sw.parse_frontmatter(["  name: my-skill"])
        self.assertEqual(len(errors), 1)
        self.assertIn("unexpected indentation", errors[0])

    def test_empty_key(self):
        data, errors = sw.parse_frontmatter([": value"])
        self.assertEqual(len(errors), 1)

    def test_empty_value_is_none(self):
        data, errors = sw.parse_frontmatter(["name: my-skill", "license:"])
        self.assertEqual(errors, [])
        self.assertIsNone(data["license"])


class SkillValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def analyse(self, dirname="my-skill", frontmatter=None, body="# Steps\n\n1. Do it.\n", extras=None):
        skill_dir = make_skill(self.base, dirname, frontmatter, body, extras)
        return sw.analyse_skill(skill_dir / "SKILL.md")

    def test_valid_skill_passes(self):
        skill = self.analyse()
        self.assertEqual(skill.status, "PASS", codes(skill))
        self.assertEqual(skill.name, "my-skill")
        self.assertGreater(skill.meta_tokens, 0)
        self.assertGreater(skill.body_tokens, 0)

    def test_missing_frontmatter(self):
        skill_dir = self.base / "my-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text("# no frontmatter\n", encoding="utf-8")
        skill = sw.analyse_skill(skill_dir / "SKILL.md")
        self.assertEqual(skill.status, "ERROR")
        self.assertIn("E001", codes(skill))

    def test_unclosed_frontmatter(self):
        skill_dir = self.base / "my-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text("---\nname: my-skill\n", encoding="utf-8")
        skill = sw.analyse_skill(skill_dir / "SKILL.md")
        self.assertIn("E002", codes(skill))

    def test_missing_name(self):
        skill = self.analyse(frontmatter="description: %s\n" % GOOD_DESC)
        self.assertIn("E010", codes(skill))

    def test_missing_description(self):
        skill = self.analyse(frontmatter="name: my-skill\n")
        self.assertIn("E020", codes(skill))

    def test_name_uppercase(self):
        skill = self.analyse("My-Skill", frontmatter="name: My-Skill\ndescription: %s\n" % GOOD_DESC)
        self.assertIn("E012", codes(skill))

    def test_name_leading_hyphen(self):
        skill = self.analyse("-my-skill", frontmatter="name: -my-skill\ndescription: %s\n" % GOOD_DESC)
        self.assertIn("E013", codes(skill))

    def test_name_double_hyphen(self):
        skill = self.analyse("my--skill", frontmatter="name: my--skill\ndescription: %s\n" % GOOD_DESC)
        self.assertIn("E014", codes(skill))

    def test_name_too_long(self):
        name = "a" * 65
        skill = self.analyse(name, frontmatter="name: %s\ndescription: %s\n" % (name, GOOD_DESC))
        self.assertIn("E011", codes(skill))

    def test_name_directory_mismatch(self):
        skill = self.analyse("other-dir", frontmatter="name: my-skill\ndescription: %s\n" % GOOD_DESC)
        self.assertIn("E015", codes(skill))

    def test_description_too_long(self):
        desc = "Use when " + "x" * 1020
        skill = self.analyse(frontmatter="name: my-skill\ndescription: %s\n" % desc)
        self.assertIn("E021", codes(skill))

    def test_description_short_warns(self):
        skill = self.analyse(frontmatter="name: my-skill\ndescription: Helps with notes. Use when asked.\n")
        self.assertIn("W030", codes(skill))

    def test_description_without_trigger_cue(self):
        desc = "Turns folders of notes into a structured report for the weekly meeting."
        skill = self.analyse(frontmatter="name: my-skill\ndescription: %s\n" % desc)
        self.assertIn("W031", codes(skill))

    def test_multilingual_trigger_cue_accepted(self):
        desc = "메모 폴더를 주간 보고서로 정리합니다. 사용할 때: 주간 보고가 필요할 경우."
        skill = self.analyse(frontmatter="name: my-skill\ndescription: %s\n" % desc)
        self.assertNotIn("W031", codes(skill))

    def test_compatibility_too_long(self):
        skill = self.analyse(
            frontmatter="name: my-skill\ndescription: %s\ncompatibility: %s\n" % (GOOD_DESC, "x" * 501)
        )
        self.assertIn("E022", codes(skill))

    def test_metadata_must_be_string_map(self):
        skill = self.analyse(
            frontmatter="name: my-skill\ndescription: %s\nmetadata:\n  - a\n  - b\n" % GOOD_DESC
        )
        self.assertIn("E023", codes(skill))

    def test_metadata_nested_value_rejected(self):
        skill = self.analyse(
            frontmatter="name: my-skill\ndescription: %s\nmetadata:\n  nested:\n    key: value\n" % GOOD_DESC
        )
        # nested map is flattened as a string key; value is None -> not a string
        self.assertIn("E023", codes(skill))

    def test_allowed_tools_must_be_string(self):
        skill = self.analyse(
            frontmatter="name: my-skill\ndescription: %s\nallowed-tools:\n  - Bash\n" % GOOD_DESC
        )
        self.assertIn("E024", codes(skill))

    def test_allowed_tools_string_ok(self):
        skill = self.analyse(
            frontmatter="name: my-skill\ndescription: %s\nallowed-tools: Bash(git:*) Read\n" % GOOD_DESC
        )
        self.assertEqual(skill.status, "PASS", codes(skill))

    def test_unknown_field_warns(self):
        skill = self.analyse(frontmatter="name: my-skill\ndescription: %s\nfoo: bar\n" % GOOD_DESC)
        self.assertIn("W054", codes(skill))

    def test_body_over_500_lines(self):
        body = "\n".join("line %d" % i for i in range(501))
        skill = self.analyse(body=body)
        self.assertIn("W040", codes(skill))

    def test_body_over_5000_tokens(self):
        body = " ".join(["word"] * 6000)  # ~6000 tokens
        skill = self.analyse(body=body)
        self.assertIn("W041", codes(skill))

    def test_empty_body_warns(self):
        skill = self.analyse(body="")
        self.assertIn("W042", codes(skill))

    def test_missing_reference(self):
        skill = self.analyse(body="# Steps\n\nRun `scripts/missing.py` first.\n")
        self.assertIn("W050", codes(skill))

    def test_existing_reference_ok(self):
        skill = self.analyse(
            body="# Steps\n\nRun `scripts/run.py` first.\n",
            extras={"scripts/run.py": "print('ok')\n"},
        )
        self.assertNotIn("W050", codes(skill))
        self.assertEqual(skill.referenced_files, ["scripts/run.py"])

    def test_markdown_link_reference(self):
        skill = self.analyse(
            body="# Steps\n\nSee [the guide](references/guide.md) for details.\n",
            extras={"references/guide.md": "# guide\n"},
        )
        self.assertNotIn("W050", codes(skill))
        self.assertIn("references/guide.md", skill.referenced_files)

    def test_reference_too_deep(self):
        skill = self.analyse(
            body="# Steps\n\nSee `references/sub/deep.md`.\n",
            extras={"references/sub/deep.md": "deep\n"},
        )
        self.assertIn("W051", codes(skill))

    def test_urls_and_anchors_ignored(self):
        skill = self.analyse(
            body="# Steps\n\nSee [docs](https://example.com/a.md) and [here](#steps).\n"
        )
        self.assertNotIn("W050", codes(skill))

    def test_unreadable_file(self):
        skill_dir = self.base / "bin-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_bytes(b"\xff\xfe\x00bad")
        skill = sw.analyse_skill(skill_dir / "SKILL.md")
        self.assertIn("E000", codes(skill))

    def test_reference_weight_counts_referenced_text_files(self):
        extras = {
            "scripts/run.py": "print('ok')\n" * 10,
            "references/guide.md": "# Guide\n\n" + "word " * 100,
        }
        skill = self.analyse(
            body="# Steps\n\nRun `scripts/run.py` and read `references/guide.md`.\n",
            extras=extras,
        )
        expected = sw.estimate_tokens(extras["scripts/run.py"]) + sw.estimate_tokens(
            extras["references/guide.md"]
        )
        self.assertEqual(skill.reference_tokens, expected)
        self.assertGreater(skill.reference_tokens, 0)

    def test_reference_weight_skips_binary_files(self):
        skill_dir = make_skill(
            self.base,
            "my-skill",
            body="# Steps\n\nSee `assets/logo.png` and `references/notes.md`.\n",
            extras={"references/notes.md": "text\n"},
        )
        (skill_dir / "assets").mkdir()
        (skill_dir / "assets" / "logo.png").write_bytes(b"\x89PNG\x00\x00binary")
        skill = sw.analyse_skill(skill_dir / "SKILL.md")
        self.assertIn("assets/logo.png", skill.referenced_files)
        self.assertEqual(skill.reference_tokens, sw.estimate_tokens("text\n"))

    def test_unreferenced_bundled_file_warns(self):
        skill = self.analyse(
            body="# Steps\n\nRead `references/guide.md`.\n",
            extras={
                "references/guide.md": "# guide\n",
                "references/old.md": "old\n",
                "scripts/unused.py": "pass\n",
            },
        )
        messages = [f.message for f in skill.findings if f.code == "W056"]
        self.assertEqual(len(messages), 2, messages)
        self.assertTrue(any("references/old.md" in m for m in messages))
        self.assertTrue(any("scripts/unused.py" in m for m in messages))

    def test_wildcard_and_folder_mentions_count_as_references(self):
        skill = self.analyse(
            body="# Steps\n\nRun `scripts/*.py`, then see references/ for details.\n",
            extras={"scripts/a.py": "a\n", "scripts/b.py": "b\n", "references/x.md": "x\n"},
        )
        self.assertNotIn("W056", codes(skill))

    def test_referenced_file_is_not_flagged_as_unreferenced(self):
        skill = self.analyse(
            body="# Steps\n\nSee `references/guide.md`.\n",
            extras={"references/guide.md": "# guide\n"},
        )
        self.assertNotIn("W056", codes(skill))


class CrossCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def report(self, **kwargs):
        report, problems = sw.build_report([str(self.base)], **kwargs)
        self.assertEqual(problems, [])
        return report

    def test_overlap_detected(self):
        desc_a = "Write release notes from git history. Use when the user asks for release notes."
        desc_b = "Write release notes from git commit history and tag notes. Use when the user asks for release notes or a changelog."
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % desc_a)
        make_skill(self.base, "beta", "name: beta\ndescription: %s\n" % desc_b)
        report = self.report()
        found = {s.name: codes(s) for s in report.skills}
        self.assertIn("W052", found["alpha"])
        self.assertIn("W052", found["beta"])

    def test_unrelated_descriptions_no_overlap(self):
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: Export invoices to PDF. Use when the user asks for an invoice PDF.\n",
        )
        make_skill(
            self.base,
            "beta",
            "name: beta\ndescription: Plan a vegetable garden by season. Use when the user asks for planting dates.\n",
        )
        report = self.report()
        self.assertNotIn("W052", codes(report.skills[0]))

    def test_overlap_can_be_disabled(self):
        desc = "Write release notes from git history. Use when the user asks for release notes."
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % desc)
        make_skill(self.base, "beta", "name: beta\ndescription: %s\n" % desc)
        report = self.report(overlap_threshold=0.0)
        self.assertNotIn("W052", codes(report.skills[0]))

    DUPLICATE_BODY = (
        "# Workflow\n\n"
        "Collect every commit message from the current branch, sort them into added, changed, fixed and removed, "
        "rewrite each subject line for readers, drop merge commits and version bumps, then write one short paragraph "
        "for each group with the requester name, date, repository and tag.\n"
    )

    def test_duplicate_body_warns(self):
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: Summarise git history for a release. Use when the user asks for the release summary.\n",
            body=self.DUPLICATE_BODY,
        )
        make_skill(
            self.base,
            "beta",
            "name: beta\ndescription: Plan seasonal vegetable planting dates. Use when the user asks about garden beds.\n",
            body=self.DUPLICATE_BODY,
        )
        report = self.report()
        found = {s.name: codes(s) for s in report.skills}
        self.assertIn("W055", found["alpha"])
        self.assertIn("W055", found["beta"])
        self.assertNotIn("W052", found["alpha"])

    def test_short_identical_bodies_are_not_flagged(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        make_skill(
            self.base,
            "beta",
            "name: beta\ndescription: Plan a tomato watering rota for July. Use when the user asks about garden watering.\n",
        )
        report = self.report()
        for skill in report.skills:
            self.assertNotIn("W055", codes(skill))

    def test_body_overlap_can_be_disabled(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC, body=self.DUPLICATE_BODY)
        make_skill(
            self.base,
            "beta",
            "name: beta\ndescription: Plan a tomato watering rota for July. Use when the user asks about garden watering.\n",
            body=self.DUPLICATE_BODY,
        )
        report = self.report(overlap_threshold=0.0)
        for skill in report.skills:
            self.assertNotIn("W055", codes(skill))

    def test_ignore_skips_matching_directory(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        make_skill(
            self.base,
            "vendor-beta",
            "name: vendor-beta\ndescription: Plan a tomato watering rota for July. Use when the user asks about garden watering.\n",
        )
        report = self.report(ignore=["vendor-*"])
        self.assertEqual([s.name for s in report.skills], ["alpha"])

    def test_duplicate_name(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        make_skill(self.base, "alpha-copy", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        report = self.report(overlap_threshold=0.0)
        self.assertIn("W053", codes(report.skills[0]))
        self.assertIn("W053", codes(report.skills[1]))

    def test_budget_warning(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        report = self.report(budget=10)
        self.assertIn("W060", [f.code for f in report.global_findings])

    def test_budget_zero_disables(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        report = self.report(budget=0)
        self.assertNotIn("W060", [f.code for f in report.global_findings])

    def test_discovery_skips_node_modules(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        make_skill(self.base / "node_modules", "hidden", "name: hidden\ndescription: %s\n" % GOOD_DESC)
        report = self.report()
        self.assertEqual(len(report.skills), 1)

    def test_discovery_single_file(self):
        skill_dir = make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        report, problems = sw.build_report([str(skill_dir / "SKILL.md")])
        self.assertEqual(problems, [])
        self.assertEqual(len(report.skills), 1)

    def test_missing_path_is_problem(self):
        report, problems = sw.build_report([str(self.base / "nope")])
        self.assertIsNone(report)
        self.assertEqual(len(problems), 1)

    def test_not_skill_file_is_problem(self):
        other = self.base / "README.md"
        other.write_text("hi", encoding="utf-8")
        report, problems = sw.build_report([str(other)])
        self.assertIsNone(report)
        self.assertIn("not a SKILL.md", problems[0])

    def test_empty_directory_no_skills(self):
        report, problems = sw.build_report([str(self.base)])
        self.assertEqual(problems, [])
        self.assertEqual(report.skills, [])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_skill_exit_zero(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, err = run_cli([str(self.base), "--no-color"] if False else [str(self.base)])
        self.assertEqual(code, 0, out + err)
        self.assertIn("1 skill", out)
        self.assertIn("PASS", out)

    def test_error_exit_one(self):
        make_skill(self.base, "alpha", "description: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base)])
        self.assertEqual(code, 1)
        self.assertIn("E010", out)

    def test_strict_turns_warnings_into_exit_one(self):
        make_skill(self.base, "alpha", frontmatter="name: alpha\ndescription: Helps with notes. Use when asked.\n")
        code, out, _ = run_cli([str(self.base)])
        self.assertEqual(code, 0)
        self.assertIn("W030", out)
        code, _, _ = run_cli([str(self.base), "--strict"])
        self.assertEqual(code, 1)

    def test_json_output(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["version"], sw.__version__)
        self.assertEqual(payload["summary"]["skill_count"], 1)
        self.assertEqual(payload["skills"][0]["name"], "alpha")
        self.assertIn("findings", payload["skills"][0])

    def test_missing_path_exit_two(self):
        code, _, err = run_cli([str(self.base / "missing")])
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)

    def test_no_skills_exit_one(self):
        code, _, err = run_cli([str(self.base)])
        self.assertEqual(code, 1)
        self.assertIn("no SKILL.md", err)

    def test_bad_overlap_rejected(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli([str(self.base), "--overlap", "1.5"])
        self.assertEqual(ctx.exception.code, 2)

    def test_bad_budget_rejected(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli([str(self.base), "--budget", "-1"])
        self.assertEqual(ctx.exception.code, 2)

    def test_color_always_contains_ansi(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base), "--color", "always"])
        self.assertEqual(code, 0)
        self.assertIn("\x1b[", out)

    def test_color_never_has_no_ansi(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base), "--color", "never"])
        self.assertNotIn("\x1b[", out)

    def test_ignore_option_is_repeatable(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        make_skill(
            self.base,
            "vendor-beta",
            "name: vendor-beta\ndescription: Plan a tomato watering rota for July. Use when the user asks about garden watering.\n",
        )
        make_skill(
            self.base,
            "gamma",
            "name: gamma\ndescription: Export invoices to PDF. Use when the user asks for an invoice PDF.\n",
        )
        code, out, _ = run_cli([str(self.base), "--ignore", "vendor-*", "--ignore", "gamma", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual([s["name"] for s in payload["skills"]], ["alpha"])

    def test_json_summary_has_reference_tokens(self):
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: %s\n" % GOOD_DESC,
            body="# Steps\n\nSee `references/guide.md`.\n",
            extras={"references/guide.md": "# Guide\n\n" + "word " * 50},
        )
        code, out, _ = run_cli([str(self.base), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["summary"]["reference_tokens"], payload["skills"][0]["reference_tokens"])
        self.assertGreater(payload["summary"]["reference_tokens"], 0)


class ExampleTests(unittest.TestCase):
    def test_examples_report(self):
        report, problems = sw.build_report([str(ROOT / "examples" / "skills")])
        self.assertEqual(problems, [])
        self.assertEqual(len(report.skills), 3)
        by_name = {s.name: s for s in report.skills}
        self.assertEqual(by_name["weekly-report"].status, "PASS")
        self.assertIn("W052", codes(by_name["changelog-writer"]))
        self.assertIn("W052", codes(by_name["release-notes"]))
        # referenced example files exist
        self.assertIn("scripts/collect_commits.py", by_name["changelog-writer"].referenced_files)
        self.assertIn("references/style-guide.md", by_name["release-notes"].referenced_files)
        self.assertIn("references/metrics.md", by_name["weekly-report"].referenced_files)

    def test_examples_cli_json(self):
        code, out, _ = run_cli([str(ROOT / "examples" / "skills"), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["summary"]["skill_count"], 3)
        self.assertEqual(payload["summary"]["errors"], 0)
        self.assertEqual(payload["summary"]["warnings"], 2)

    def test_examples_strict_fails_on_overlap(self):
        code, out, _ = run_cli([str(ROOT / "examples" / "skills"), "--strict"])
        self.assertEqual(code, 1)

    def test_json_serializable(self):
        report, _ = sw.build_report([str(ROOT / "examples" / "skills")])
        json.dumps(report.to_dict(), ensure_ascii=False)

    def test_examples_reference_weight_and_no_unreferenced_files(self):
        report, _ = sw.build_report([str(ROOT / "examples" / "skills")])
        self.assertEqual(report.reference_tokens, sum(s.reference_tokens for s in report.skills))
        self.assertGreater(report.reference_tokens, 0)
        for skill in report.skills:
            self.assertNotIn("W056", codes(skill), skill.name)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name) / "skills"
        self.base.mkdir()
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        make_skill(
            self.base,
            "beta",
            "name: beta\ndescription: Plan a tomato watering rota for July. Use when the user asks about garden watering.\n",
        )
        self.baseline_path = Path(self.tmp.name) / "baseline.json"

    def tearDown(self):
        self.tmp.cleanup()

    def report(self):
        report, problems = sw.build_report([str(self.base)])
        self.assertEqual(problems, [])
        return report

    def save_baseline(self):
        snapshot = sw.baseline_snapshot(self.report())
        self.baseline_path.write_text(json.dumps(snapshot), encoding="utf-8")
        return snapshot

    # -- snapshot and parser --------------------------------------------
    def test_snapshot_shape(self):
        snapshot = sw.baseline_snapshot(self.report())
        self.assertEqual(snapshot["tool"], "skillweight")
        self.assertEqual(snapshot["baseline_format"], sw.BASELINE_FORMAT)
        self.assertEqual(snapshot["summary"]["skill_count"], 2)
        self.assertEqual(
            snapshot["summary"]["startup_metadata_tokens"], self.report().startup_tokens
        )
        self.assertEqual([s["name"] for s in snapshot["skills"]], ["alpha", "beta"])
        self.assertIn("findings", snapshot["skills"][0])

    def test_snapshot_is_json_serializable_and_validates(self):
        snapshot = json.loads(json.dumps(sw.baseline_snapshot(self.report())))
        self.assertEqual(sw.parse_baseline(snapshot)["summary"]["skill_count"], 2)

    def test_parse_baseline_rejects_other_document(self):
        with self.assertRaises(sw.BaselineError):
            sw.parse_baseline({"tool": "something-else"})
        with self.assertRaises(sw.BaselineError):
            sw.parse_baseline([])

    def test_parse_baseline_rejects_unknown_format(self):
        snapshot = sw.baseline_snapshot(self.report())
        snapshot["baseline_format"] = 99
        with self.assertRaises(sw.BaselineError):
            sw.parse_baseline(snapshot)

    def test_parse_baseline_rejects_missing_summary_or_bad_skill(self):
        snapshot = sw.baseline_snapshot(self.report())
        del snapshot["summary"]
        with self.assertRaises(sw.BaselineError):
            sw.parse_baseline(snapshot)
        snapshot = sw.baseline_snapshot(self.report())
        snapshot["skills"][0]["meta_tokens"] = "41"
        with self.assertRaises(sw.BaselineError):
            sw.parse_baseline(snapshot)

    # -- comparison ------------------------------------------------------
    def test_identical_scan_has_no_change(self):
        baseline = self.save_baseline()
        comparison = sw.compare_baseline(self.report(), baseline)
        for key in ("startup_metadata_tokens", "body_tokens", "skill_count", "errors", "warnings"):
            self.assertEqual(comparison["summary"][key]["delta"], 0, key)
        self.assertEqual(comparison["added"], [])
        self.assertEqual(comparison["removed"], [])
        self.assertEqual(comparison["changed"], [])
        self.assertEqual(comparison["new_findings"], [])
        self.assertEqual(comparison["resolved_findings"], [])
        self.assertFalse(comparison["regression"])

    def test_growth_is_reported_per_skill(self):
        baseline = self.save_baseline()
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: %s Also writes the cover note.\n"
            % GOOD_DESC.replace("weekly", "monthly"),
        )
        comparison = sw.compare_baseline(self.report(), baseline)
        self.assertGreater(comparison["summary"]["startup_metadata_tokens"]["delta"], 0)
        changed = {entry["label"]: entry for entry in comparison["changed"]}
        self.assertIn("alpha", changed)
        self.assertGreater(changed["alpha"]["meta_delta"], 0)
        self.assertEqual(changed["alpha"]["meta_before"], baseline["skills"][0]["meta_tokens"])
        self.assertFalse(comparison["regression"])

    def test_added_and_removed_skills(self):
        baseline = self.save_baseline()
        (self.base / "beta" / "SKILL.md").unlink()
        make_skill(self.base, "gamma", "name: gamma\ndescription: Export invoices to PDF. Use when the user asks for an invoice PDF.\n")
        comparison = sw.compare_baseline(self.report(), baseline)
        self.assertEqual(comparison["added"], ["gamma"])
        self.assertEqual(comparison["removed"], ["beta"])
        self.assertEqual(comparison["summary"]["skill_count"]["delta"], 0)

    def test_new_and_resolved_findings(self):
        baseline = self.save_baseline()
        # alpha loses its when-to-use cue, so W031 appears in the new scan
        make_skill(self.base, "alpha", "name: alpha\ndescription: Turns a folder of notes into a weekly report and weekly summary for a progress overview of notes.\n")
        make_skill(
            self.base,
            "beta",
            "name: beta\ndescription: Plan a tomato watering rota for July. Use when the user asks about garden watering.\n",
        )
        comparison = sw.compare_baseline(self.report(), baseline)
        new_codes = {entry["code"] for entry in comparison["new_findings"]}
        self.assertIn("W031", new_codes)
        # baseline had no findings; nothing was resolved
        self.assertEqual(comparison["resolved_findings"], [])

    def test_resolved_finding_is_reported(self):
        make_skill(self.base, "gamma", "name: gamma\ndescription: Short.\n")
        baseline = self.save_baseline()
        gamma_before = [s for s in baseline["skills"] if s["name"] == "gamma"][0]
        self.assertTrue(any(f["code"] == "W030" for f in gamma_before["findings"]))
        make_skill(
            self.base,
            "gamma",
            "name: gamma\ndescription: Export invoices to PDF. Use when the user asks for an invoice PDF.\n",
        )
        comparison = sw.compare_baseline(self.report(), baseline)
        resolved = {entry["code"] for entry in comparison["resolved_findings"]}
        self.assertIn("W030", resolved)
        self.assertEqual([entry for entry in comparison["new_findings"] if entry["skill"] == "gamma"], [])

    def test_max_growth_marks_regression_only_when_exceeded(self):
        baseline = self.save_baseline()
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: %s Also mentions a summary appendix for readers.\n" % GOOD_DESC,
        )
        grown = sw.compare_baseline(self.report(), baseline)
        growth = grown["growth"]
        self.assertGreater(growth, 0)
        self.assertFalse(sw.compare_baseline(self.report(), baseline, max_growth=growth)["regression"])
        self.assertTrue(sw.compare_baseline(self.report(), baseline, max_growth=growth - 1)["regression"])
        self.assertTrue(sw.compare_baseline(self.report(), baseline, max_growth=0)["regression"])

    # -- CLI -------------------------------------------------------------
    def test_cli_save_baseline_writes_snapshot(self):
        code, out, err = run_cli([str(self.base), "--save-baseline", str(self.baseline_path)])
        self.assertEqual(code, 0, out + err)
        self.assertIn("Baseline saved", out)
        payload = json.loads(self.baseline_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["summary"]["skill_count"], 2)

    def test_cli_baseline_compare_text(self):
        self.save_baseline()
        code, out, _ = run_cli([str(self.base), "--baseline", str(self.baseline_path)])
        self.assertEqual(code, 0)
        self.assertIn("Baseline · %s" % self.baseline_path, out)
        self.assertIn("startup metadata", out)
        self.assertIn("(0)", out)

    def test_cli_baseline_compare_json(self):
        self.save_baseline()
        code, out, _ = run_cli([str(self.base), "--baseline", str(self.baseline_path), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertIn("baseline", payload)
        self.assertEqual(payload["baseline"]["summary"]["startup_metadata_tokens"]["delta"], 0)
        self.assertFalse(payload["baseline"]["regression"])

    def test_cli_json_save_baseline_note(self):
        code, out, _ = run_cli([str(self.base), "--json", "--save-baseline", str(self.baseline_path)])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["baseline_saved"], str(self.baseline_path))
        self.assertTrue(self.baseline_path.exists())

    def test_cli_max_growth_fails_on_growth(self):
        self.save_baseline()
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: %s Also mentions a summary appendix for readers.\n" % GOOD_DESC,
        )
        code, out, _ = run_cli(
            [str(self.base), "--baseline", str(self.baseline_path), "--max-growth", "1"]
        )
        self.assertEqual(code, 1)
        self.assertIn("REGRESSION", out)
        code, _, _ = run_cli([str(self.base), "--baseline", str(self.baseline_path)])
        self.assertEqual(code, 0, "without --max-growth growth alone never fails")

    def test_cli_max_growth_ok_within_limit(self):
        self.save_baseline()
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: %s Also mentions a summary appendix.\n" % GOOD_DESC,
        )
        code, out, _ = run_cli(
            [str(self.base), "--baseline", str(self.baseline_path), "--max-growth", "200"]
        )
        self.assertEqual(code, 0, out)
        self.assertIn("OK — startup metadata change", out)

    def test_cli_compare_then_overwrite_baseline(self):
        self.save_baseline()
        make_skill(
            self.base,
            "alpha",
            "name: alpha\ndescription: %s Also mentions a summary appendix.\n" % GOOD_DESC,
        )
        argv = [
            str(self.base),
            "--baseline",
            str(self.baseline_path),
            "--save-baseline",
            str(self.baseline_path),
            "--max-growth",
            "0",
        ]
        code, out, _ = run_cli(argv)
        self.assertEqual(code, 1)
        self.assertIn("REGRESSION", out)
        # the snapshot now records the larger scan, so the next run is clean
        code, out, _ = run_cli(argv)
        self.assertEqual(code, 0, out)
        self.assertNotIn("REGRESSION", out)

    def test_cli_max_growth_requires_baseline(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli([str(self.base), "--max-growth", "5"])
        self.assertEqual(ctx.exception.code, 2)

    def test_cli_negative_max_growth_rejected(self):
        self.save_baseline()
        with self.assertRaises(SystemExit) as ctx:
            run_cli([str(self.base), "--baseline", str(self.baseline_path), "--max-growth", "-1"])
        self.assertEqual(ctx.exception.code, 2)

    def test_cli_missing_baseline_file_exit_two(self):
        code, _, err = run_cli([str(self.base), "--baseline", str(self.baseline_path)])
        self.assertEqual(code, 2)
        self.assertIn("cannot read baseline", err)

    def test_cli_corrupt_or_foreign_baseline_exit_two(self):
        self.baseline_path.write_text("not json", encoding="utf-8")
        code, _, err = run_cli([str(self.base), "--baseline", str(self.baseline_path)])
        self.assertEqual(code, 2)
        self.assertIn("cannot read baseline", err)
        self.baseline_path.write_text(json.dumps({"tool": "other"}), encoding="utf-8")
        code, _, err = run_cli([str(self.base), "--baseline", str(self.baseline_path)])
        self.assertEqual(code, 2)
        self.assertIn("not a skillweight baseline", err)

    def test_cli_unwritable_save_baseline_exit_two(self):
        code, _, err = run_cli([str(self.base), "--save-baseline", str(self.base)])
        self.assertEqual(code, 2)
        self.assertIn("cannot write baseline", err)


class SarifTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.sarif_path = self.base / "skillweight.sarif"

    def tearDown(self):
        self.tmp.cleanup()

    def test_sarif_stdout_document_shape(self):
        make_skill(self.base, "alpha", "description: %s\n" % GOOD_DESC)
        code, out, err = run_cli([str(self.base), "--sarif", "-"])
        self.assertEqual(code, 1, out + err)
        payload = json.loads(out)
        self.assertEqual(payload["version"], "2.1.0")
        self.assertEqual(payload["$schema"], sw.SARIF_SCHEMA)
        run = payload["runs"][0]
        self.assertEqual(run["tool"]["driver"]["name"], "skillweight")
        self.assertEqual(run["tool"]["driver"]["version"], sw.__version__)
        result = run["results"][0]
        self.assertEqual(result["ruleId"], "E010")
        self.assertEqual(result["level"], "error")
        self.assertIn("name", result["message"]["text"])
        location = result["locations"][0]["physicalLocation"]
        self.assertTrue(location["artifactLocation"]["uri"].endswith("alpha/SKILL.md"))
        self.assertEqual(location["region"]["startLine"], 1)
        self.assertEqual(result["properties"]["skill"], "alpha")
        rule = run["tool"]["driver"]["rules"][0]
        self.assertEqual(rule["id"], "E010")
        self.assertEqual(rule["defaultConfiguration"]["level"], "error")
        self.assertTrue(rule["shortDescription"]["text"])

    def test_sarif_warning_level_and_rules_only_reported(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: Helps with notes. Use when asked.\n")
        code, out, _ = run_cli([str(self.base), "--sarif", "-"])
        self.assertEqual(code, 0)
        run = json.loads(out)["runs"][0]
        self.assertEqual([r["ruleId"] for r in run["results"]], ["W030"])
        self.assertEqual(run["results"][0]["level"], "warning")
        self.assertEqual([r["id"] for r in run["tool"]["driver"]["rules"]], ["W030"])
        self.assertEqual(run["tool"]["driver"]["rules"][0]["defaultConfiguration"]["level"], "warning")

    def test_sarif_clean_scan_has_no_results(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base), "--sarif", "-"])
        self.assertEqual(code, 0)
        run = json.loads(out)["runs"][0]
        self.assertEqual(run["results"], [])
        self.assertEqual(run["tool"]["driver"]["rules"], [])

    def test_sarif_file_written_and_text_report_kept(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, err = run_cli([str(self.base), "--sarif", str(self.sarif_path)])
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASS", out)
        self.assertIn("SARIF report saved", out)
        payload = json.loads(self.sarif_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], "2.1.0")
        self.assertEqual(payload["runs"][0]["results"], [])

    def test_sarif_global_budget_finding_has_no_location(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base), "--budget", "1", "--sarif", "-"])
        self.assertEqual(code, 0)
        results = json.loads(out)["runs"][0]["results"]
        self.assertEqual([r["ruleId"] for r in results], ["W060"])
        self.assertNotIn("locations", results[0])

    def test_sarif_stdout_with_json_rejected(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        with self.assertRaises(SystemExit) as ctx:
            run_cli([str(self.base), "--json", "--sarif", "-"])
        self.assertEqual(ctx.exception.code, 2)

    def test_json_stdout_with_sarif_file(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, out, _ = run_cli([str(self.base), "--json", "--sarif", str(self.sarif_path)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["summary"]["skill_count"], 1)
        self.assertTrue(self.sarif_path.exists())

    def test_unwritable_sarif_file_exit_two(self):
        make_skill(self.base, "alpha", "name: alpha\ndescription: %s\n" % GOOD_DESC)
        code, _, err = run_cli([str(self.base), "--sarif", str(self.base)])
        self.assertEqual(code, 2)
        self.assertIn("cannot write SARIF report", err)

    def test_sarif_uri_relative_to_working_directory(self):
        old = os.getcwd()
        os.chdir(str(ROOT))
        try:
            code, out, _ = run_cli(["examples/skills", "--sarif", "-"])
        finally:
            os.chdir(old)
        self.assertEqual(code, 0)
        uris = [
            r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
            for r in json.loads(out)["runs"][0]["results"]
        ]
        self.assertIn("examples/skills/changelog-writer/SKILL.md", uris)


if __name__ == "__main__":
    unittest.main(verbosity=2)
