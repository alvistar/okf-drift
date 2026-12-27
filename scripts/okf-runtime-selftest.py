#!/usr/bin/env python3
"""Offline regressions for gate/recall process boundaries, paths and JSON transport.

Run with python3 scripts/okf-runtime-selftest.py. Fixtures replace only okf;
real shell and Perl execute the scripts under test. No network or shared cache.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parent

GIT_ID = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
          "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
TODAY = datetime.date.today().isoformat()


def pin_scripts(root: Path, names: tuple[str, ...], *, fill_cache: bool = True) -> Path:
    """A v0.7.0 lockfile in `root` pinning the working-tree bytes of `names`; the cache
    holds those bytes when `fill_cache`. Returns the XDG cache home."""
    cache = root / "cache/okf-drift/v0.7.0"
    cache.mkdir(parents=True, exist_ok=True)
    lines = ["v0.7.0"]
    for name in names:
        data = (SCRIPTS / name).read_bytes()
        if fill_cache:
            (cache / name).write_bytes(data)
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (root / ".okf-drift-version").write_text("\n".join(lines) + "\n")
    return root / "cache"


class RuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="okf-runtime-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bundle = self.root / "knowledge"
        (self.bundle / "project").mkdir(parents=True)
        (self.bundle / "index.md").write_text('---\nokf_version: "0.3"\ntitle: Fixture\ndescription: Fixture bundle.\n---\n')
        (self.bundle / "project/index.md").write_text(
            "- [State](/project/state.md) — Fixture state.\n"
        )
        (self.bundle / "project/state.md").write_text(
            "---\ntype: Reference\ntitle: State\ndescription: Fixture state.\n"
            "last_updated: 2026-09-16\ncode_refs: []\n---\n"
            "# State\n\n**Working:**\n- Fixture.\n\n"
            "**Not yet built:**\n- Nothing.\n\n**Known issues:**\n- None.\n"
        )
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.stub = self.root / "bin"
        self.stub.mkdir()
        for name, text in {
            "okf": '#!/bin/sh\ncase "$1" in\nversion) echo "okf v0.9.0";;\nvalidate) cat "$FIXTURE/validate.json"; exit "${VALIDATE_EXIT:-0}";;\nsearch) cat "$FIXTURE/search.json"; exit "${SEARCH_EXIT:-0}";;\nesac\n',
        }.items():
            path = self.stub / name
            path.write_text(text)
            path.chmod(0o755)
        self.env = dict(os.environ, FIXTURE=str(self.root), TMPDIR=str(self.root), **GIT_ID,
                        PATH=str(self.stub) + os.pathsep + os.environ["PATH"])
        self.env.pop("OKF_DRIFT_ROOT", None)
        if os.environ.get("OKF_SELFTEST_PINNED") == "1":
            # The exact unpublished runtime bytes, pinned in a fixture release cache.
            # No scripts live in the consumer; exercise all 13 contracts via the launcher.
            cache = self.root / "cache/okf-drift/v0.7.0"
            cache.mkdir(parents=True)
            self.env["XDG_CACHE_HOME"] = str(self.root / "cache")
            lines = ["v0.7.0"]
            for name in ("okf-check.sh", "okf-recall.sh", "okf-tidy.sh"):
                data = (SCRIPTS / name).read_bytes()
                (cache / name).write_bytes(data)
                lines.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
            (self.root / ".okf-drift-version").write_text("\n".join(lines) + "\n")
        self.payload("validate", {"gate_passed": True, "is_conformant": True})
        self.payload("search", [{"concept_id": "project/state", "description": "Fixture state.", "score": 1}])

    def payload(self, name: str, value: object) -> None:
        (self.root / f"{name}.json").write_text(json.dumps(value))

    def run_script(self, script: str, bundle: str = "knowledge") -> subprocess.CompletedProcess[str]:
        args = [str(SCRIPTS / script)]
        if os.environ.get("OKF_SELFTEST_PINNED") == "1":
            args = ["sh", str(SCRIPTS / "okf-shim.sh"), "--repo-root", str(self.root), script]
        if script == "okf-recall.sh":
            args.append("fixture")
        return subprocess.run(args + [bundle], cwd=self.root, env=self.env,
                              text=True, capture_output=True)

    def assert_unusable(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("1 hit(s)", result.stdout)
        self.assertNotIn("okf gate passed", result.stdout)
        self.assertNotIn("no concept", result.stdout)

    def concept(self, rel: str, *, status: str | None = None,
                stale_after: str | None = None, code_refs: tuple[str, ...] = ()) -> None:
        """A second fixture concept, written only where a test needs one. It is deliberately
        NOT in setUp: the gate requires an index row for every concept,
        and recall requires neither."""
        path = self.bundle / f"{rel}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = ["type: Reference", "title: Second", "description: Second fixture.",
                 "last_updated: 2026-09-16"]
        if status is not None:
            lines.append(f"status: {status}")
        if stale_after is not None:
            lines.append(f"stale_after: {stale_after}")
        if code_refs:
            lines.append("code_refs:")
            lines.extend(f"  - {ref}" for ref in code_refs)
        path.write_text("---\n" + "\n".join(lines) + "\n---\n# Second\n\nBody.\n")

    def two_hits(self) -> None:
        self.payload("search", [
            {"concept_id": "project/state", "description": "Fixture state.", "score": 2},
            {"concept_id": "architecture/core", "description": "Second fixture.", "score": 1},
        ])

    def commit(self, message: str, files: dict[str, str]) -> str:
        """Write `files` (repo-relative path => text), commit everything, return the short sha."""
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True, env=self.env)
        subprocess.run(["git", "commit", "-qm", message], cwd=self.root, check=True, env=self.env)
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, env=self.env,
                              check=True, text=True, capture_output=True).stdout.strip()

    def hint_fixture(self, *code_refs: str) -> None:
        self.concept("architecture/core", status="stable", code_refs=code_refs)
        self.two_hits()
        self.commit("write the concept", {"src/lib/a.rs": "a\n", "src/lib/b.rs": "b\n"})

    def test_recall_shows_no_change_hint_when_the_code_did_not_move(self) -> None:
        self.hint_fixture("src/lib/a.rs")
        self.commit("unrelated", {"src/lib/b.rs": "b2\n"})
        result = self.run_script("okf-recall.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("code changed since", result.stdout)
        self.assertNotIn("drift", result.stdout)

    def test_recall_counts_the_commits_on_code_refs_since_the_concepts_last_commit(self) -> None:
        self.hint_fixture("src/lib/a.rs")
        self.commit("first", {"src/lib/a.rs": "a2\n"})
        sha = self.commit("second change", {"src/lib/a.rs": "a3\n"})
        result = self.run_script("okf-recall.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'code changed since this concept: 2 commit(s) on src/lib/a.rs (last {sha} '
                      f'{TODAY} "second change")', result.stdout)
        self.assertIn("1 hit(s) with a change hint", result.stdout)
        self.assertIn("the code wins", result.stdout)

    def test_recall_hints_on_file_code_refs_and_ignores_directories(self) -> None:
        """A directory under code_refs moves with every commit below it, so it hinted on
        almost every hit; --for-path still answers through it."""
        for refs in (("src/lib/",), ("src/lib",)):
            with self.subTest(refs=refs):
                self.hint_fixture(*refs)
                self.commit(f"touch b for {refs}", {"src/lib/b.rs": f"b {refs}\n"})
                self.assertNotIn("code changed since", self.run_script("okf-recall.sh").stdout)
        self.hint_fixture("src/lib/", "src/lib/a.rs")
        self.commit("touch b again", {"src/lib/b.rs": "b9\n"})
        sha = self.commit("touch a", {"src/lib/a.rs": "a9\n"})
        self.assertIn(f"1 commit(s) on src/lib/a.rs (last {sha}", self.run_script("okf-recall.sh").stdout)

    def test_recall_still_hints_on_a_file_that_was_deleted(self) -> None:
        self.hint_fixture("src/lib/a.rs")
        (self.root / "src/lib/a.rs").unlink()
        sha = self.commit("drop a", {})
        self.assertIn(f"1 commit(s) on src/lib/a.rs (last {sha}", self.run_script("okf-recall.sh").stdout)

    def test_recall_reads_unindented_code_refs_items(self) -> None:
        """The setup templates write `code_refs:` items at column zero."""
        self.concept("architecture/core", status="stable")
        path = self.bundle / "architecture/core.md"
        path.write_text(path.read_text().replace("status: stable\n", "status: stable\ncode_refs:\n- src/lib/a.rs\n"))
        self.two_hits()
        self.commit("write the concept", {"src/lib/a.rs": "a\n"})
        sha = self.commit("touch a", {"src/lib/a.rs": "a2\n"})
        result = self.run_script("okf-recall.sh")
        self.assertIn(f"1 commit(s) on src/lib/a.rs (last {sha}", result.stdout)

    def test_recall_counts_a_code_ref_with_a_symbol_fragment_on_its_file(self) -> None:
        self.hint_fixture("src/lib/a.rs#run")
        sha = self.commit("touch a", {"src/lib/a.rs": "a2\n"})
        result = self.run_script("okf-recall.sh")
        self.assertIn(f"1 commit(s) on src/lib/a.rs (last {sha}", result.stdout)

    def test_recall_shows_no_change_hint_without_code_refs(self) -> None:
        self.hint_fixture()
        self.commit("touch a", {"src/lib/a.rs": "a2\n"})
        result = self.run_script("okf-recall.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("code changed since", result.stdout)

    def test_recall_outside_git_still_searches(self) -> None:
        shutil.rmtree(self.root / ".git")
        self.concept("architecture/core", status="stable", code_refs=("src/lib/a.rs",))
        self.two_hits()
        result = self.run_script("okf-recall.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("2 hit(s)", result.stdout)
        self.assertNotIn("code changed since", result.stdout)

    def days_from_today(self, days: int) -> str:
        # UTC, like okf and the scripts: a local date would disagree for part of every day.
        today = datetime.datetime.now(datetime.timezone.utc).date()
        return (today + datetime.timedelta(days=days)).isoformat()

    def test_recall_reads_review_due_and_today_as_expired(self) -> None:
        """okf --stale fails a concept ON its stale_after day, so recall must not call that
        day current; the days before it, within the window, are `due`."""
        for days, label in ((0, "review expired"), (10, "review due"), (40, "review current")):
            with self.subTest(days=days):
                date = self.days_from_today(days)
                self.concept("architecture/core", status="stable", stale_after=date)
                self.two_hits()
                result = self.run_script("okf-recall.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                expected = label if label == "review current" else f"{label} {date}"
                self.assertIn(f"stable · {expected}\n", result.stdout)

    def test_recall_names_an_invalid_review_date(self) -> None:
        # Value: protects=an impossible stale_after is named, not hidden as "no review date"; fails_when=day_number errors fall back silently; why_new=only valid dates were tested; seam=none
        for date in ("2026-13-01", "0999-01-01"):
            with self.subTest(date=date):
                self.concept("architecture/core", status="stable", stale_after=date)
                self.two_hits()
                result = self.run_script("okf-recall.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f"review date invalid ({date})", result.stdout)

    def test_gate_fails_an_impossible_review_date_and_reads_an_empty_window_as_default(self) -> None:
        # Value: protects=okf never expires 2026-13-01, so the gate must; empty CI var keeps 30; fails_when=the timegm fallback or // default returns; why_new=new in this review; seam=none
        state = self.bundle / "project/state.md"
        base = state.read_text()
        state.write_text(base.replace("last_updated: 2026-09-16", "last_updated: 2026-09-16\nstale_after: 2026-13-01"))
        bad = self.run_script("okf-check.sh")
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertIn("stale_after: 2026-13-01 is not a real date", bad.stdout)
        state.write_text(base.replace("last_updated: 2026-09-16", f"last_updated: 2026-09-16\nstale_after: {self.days_from_today(10)}"))
        self.env["OKF_REVIEW_WINDOW_DAYS"] = ""
        due = self.run_script("okf-check.sh")
        self.assertEqual(due.returncode, 0, due.stdout + due.stderr)
        self.assertIn("due for review within 30 days", due.stdout)

    def test_recall_searches_the_project_scope_only(self) -> None:
        """okf v0.5.0+ searches ~/.okf, /etc/okf and vendor bundles by default; their ids
        have no file in the bundle."""
        log = self.root / "okf-args.log"
        okf = self.stub / "okf"
        plain = okf.read_text()
        # A v0.5.0+ binary lists -scope in `search --help`; v0.3.0 rejects the flag outright.
        for help_text, scoped in (("  -scope string", True), ("  -json", False)):
            with self.subTest(scoped=scoped):
                log.write_text("")
                okf.write_text(plain.replace(
                    'search) cat',
                    f'search) echo "$*" >> "{log}"; [ "$2" = --help ] && {{ echo "{help_text}"; exit 0; }}; cat'))
                result = self.run_script("okf-recall.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                searched = [l for l in log.read_text().splitlines() if "--help" not in l]
                self.assertEqual(len(searched), 1, log.read_text())
                self.assertEqual("--scope project" in searched[0], scoped, searched[0])

    def test_gate_warns_on_a_review_due_within_the_window(self) -> None:
        state = self.bundle / "project/state.md"
        base = state.read_text()
        for days, window, warned in ((10, None, True), (40, None, False), (40, "60", True), (0, None, False)):
            with self.subTest(days=days, window=window):
                date = self.days_from_today(days)
                state.write_text(base.replace("code_refs: []\n", f"code_refs: []\nstale_after: {date}\n"))
                if window: self.env["OKF_REVIEW_WINDOW_DAYS"] = window
                else: self.env.pop("OKF_REVIEW_WINDOW_DAYS", None)
                result = self.run_script("okf-check.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                line = f"warn  1 concept(s) due for review within {window or 30} days"
                (self.assertIn if warned else self.assertNotIn)(line, result.stdout)
                if warned:
                    self.assertIn(f"project/state.md ({date})", result.stdout)
        self.env["OKF_REVIEW_WINDOW_DAYS"] = "a month"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn("okf gate passed", result.stdout)

    def test_gate_names_a_bundle_symlinked_outside_its_parent(self) -> None:
        """okf v0.6.0 refuses such a root with no JSON; v0.3.0 loaded it as an empty bundle.
        The gate fails before calling okf, with the cause named."""
        outside = Path(tempfile.mkdtemp(prefix="okf-outside-"))
        self.addCleanup(shutil.rmtree, outside, True)
        shutil.move(str(self.bundle), outside / "knowledge")
        self.bundle.symlink_to(outside / "knowledge", target_is_directory=True)
        for spelling in ("knowledge", "knowledge/"):
            with self.subTest(bundle=spelling):
                result = self.run_script("okf-check.sh", spelling)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("outside", result.stdout)
                self.assertIn("refuses a bundle root that leaves its parent directory", result.stdout)

    def test_gate_accepts_a_bundle_symlinked_inside_its_parent(self) -> None:
        shutil.move(str(self.bundle), self.root / "kb-real")
        self.bundle.symlink_to("kb-real", target_is_directory=True)
        result = self.run_script("okf-check.sh")
        self.assertNotIn("leaves its parent directory", result.stdout)

    def gate_bundle(self) -> None:
        """Three concepts with and without `code_refs`; `project/state` is exempt."""
        rows = {
            "architecture/core": ("Core fixture.", []),
            "playbooks/thing": ("Thing fixture.", ["src/lib.rs"]),
            "playbooks/bound": ("Bound fixture.", ["src/lib.rs"]),
        }
        for rel, (desc, refs) in rows.items():
            path = self.bundle / f"{rel}.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            code_refs = "code_refs: []\n" if not refs else \
                "code_refs:\n" + "".join(f"  - {r}\n" for r in refs)
            path.write_text(
                f"---\ntype: Reference\ntitle: {rel}\ndescription: {desc}\n"
                f"last_updated: 2026-09-16\n{code_refs}---\n# {rel}\n\nBody.\n"
            )
        for directory in ("architecture", "playbooks"):
            (self.bundle / directory / "index.md").write_text("".join(
                f"- [{rel}](/{rel}.md) — {desc}\n"
                for rel, (desc, _) in rows.items() if rel.startswith(directory + "/")
            ))

    def test_gate_groups_empty_code_refs_in_one_line(self) -> None:
        self.gate_bundle()
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            "warn  1 concept(s) with empty code_refs (okf search --for-path cannot find "
            "them): architecture/core.md",
            result.stdout,
        )
        # A concept with code_refs is not listed; neither is the exempt snapshot.
        self.assertNotIn("playbooks/bound.md", result.stdout)
        self.assertNotIn("project/state.md", result.stdout)
        # And the old per-concept line is gone.
        self.assertNotIn("code_refs is empty", result.stdout)

    def test_an_index_row_reads_in_every_form_the_bundles_and_okf_write(self) -> None:
        # Value: protects=the gate reads OKF's hyphen row, the long dash of older bundles and the row `okf create` writes, and compares each description; fails_when=a form is skipped (the concept reads as not listed) or its description is not compared; why_new=only the long dash form was read; seam=none; no_claim=okf's own comparison
        self.gate_bundle()
        index = self.bundle / "architecture/index.md"
        for row in ("- [Core](/architecture/core.md) - {}", "- [Core](/architecture/core.md) \u2014 {}",
                    "* [Core](core.md) - {}", "- [Core](../architecture/core.md) - {}"):
            with self.subTest(row=row):
                index.write_text(row.format("Core fixture.") + "\n")
                result = self.run_script("okf-check.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                index.write_text(row.format("Another text.") + "\n")
                result = self.run_script("okf-check.sh")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("carries a description that is not the concept's", result.stdout)
                self.assertNotIn("not listed in", result.stdout)
        # A link that leaves the bundle, or names no Markdown file, is prose, not a row.
        index.write_text("- [Core](/architecture/core.md) - Core fixture.\n"
                         "- [Notes](../../docs/notes.md) - notes\n- [Site](https://example.com/x.md) - site\n")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_code_bundle_needs_no_state_file_and_no_log(self) -> None:
        """What is missing lives in the issues, history in git: neither file is expected,
        and their absence draws no warning."""
        shutil.rmtree(self.bundle / "project")
        self.concept("architecture/core", code_refs=("docs/adr.md",))
        (self.bundle / "architecture/index.md").write_text(
            "- [Second](/architecture/core.md) — Second fixture.\n")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("passed with no warnings", result.stdout)

    def test_a_state_file_is_free_form_and_warned_only_past_100_lines(self) -> None:
        state = self.bundle / "project/state.md"
        head = state.read_text().split("# State\n")[0] + "# State\n\nOwed:\n"
        used = head.count("\n")
        for lines, warned in ((100, False), (101, True)):
            with self.subTest(lines=lines):
                state.write_text(head + "- x\n" * (lines - used))
                result = self.run_script("okf-check.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                (self.assertIn if warned else self.assertNotIn)(
                    "warn  project/state.md: 101 lines, over 100", result.stdout)

    def test_an_old_log_is_an_archive_the_gate_does_not_judge(self) -> None:
        """A frozen log, an unfrozen one and old log entries all pass, edited or not."""
        entry = self.bundle / "log/2026-10-12-fix-abcd/log.md"
        entry.parent.mkdir(parents=True)
        entry.write_text("## Today\n* x\n")
        for text in ("# Log\n", f"# Log\n\n* edited\n\n<!-- okf-log frozen 2026-10-12 sha256:{'0' * 64} -->\nbelow\n"):
            with self.subTest(text=text):
                (self.bundle / "log.md").write_text(text)
                result = self.run_script("okf-check.sh")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn("log", result.stdout)

    def test_a_decision_may_link_only_to_decisions(self) -> None:
        """okf's orphan check asks for one link in or out; the gate no longer asks that it
        leave decisions/, which decisions met with a link nobody needed."""
        (self.bundle / "decisions").mkdir()
        rows = ""
        for slug, other in (("a", "b"), ("b", "a")):
            rows += f"- [{slug}](/decisions/{slug}.md) — Decision {slug}.\n"
            (self.bundle / f"decisions/{slug}.md").write_text(
                f"---\ntype: Decision\ntitle: {slug}\ndescription: Decision {slug}.\nstatus: stable\n"
                "date: 2026-10-01\nlast_updated: 2026-10-01\ncode_refs:\n- docs/adr.md\n---\n"
                f"# {slug}\n\nSee [{other}](/decisions/{other}.md).\n")
        (self.bundle / "decisions/index.md").write_text(rows)
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def wiki(self) -> None:
        """A wiki bundle: `.okf-profile` says wiki, no project snapshot, and one
        reference concept with no code_refs at all."""
        (self.root / ".okf-profile").write_text("wiki\n")
        shutil.rmtree(self.bundle / "project")
        (self.bundle / "reference").mkdir()
        (self.bundle / "reference/index.md").write_text(
            "- [Identity](/reference/identity.md) — Who I am.\n")
        (self.bundle / "reference/identity.md").write_text(
            "---\ntype: Reference\ntitle: Identity\ndescription: Who I am.\n"
            "last_updated: 2026-09-29\nstale_after: 2099-01-01\n---\n# Identity\n\nBody.\n")
        self.payload("search", [{"concept_id": "reference/identity",
                                 "description": "Who I am.", "score": 1}])

    def test_wiki_gate_needs_no_snapshot_or_code_refs(self) -> None:
        self.wiki()
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("warn  ", result.stdout)
        self.assertIn("passed with no warnings", result.stdout)

    def test_gate_skips_dot_directories_like_okf_validate(self) -> None:
        # A tool's state folder inside the bundle (e.g. ingestor's .ingestor/) is not
        # knowledge: okf validate does not count it, so the gate must not either.
        state = self.bundle / ".tool/reports"
        state.mkdir(parents=True)
        (state / "run-1.md").write_text("# Run 1\n\nNo frontmatter, no index row.\n")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn(".tool/", result.stdout)

    def test_wiki_recall_serves_hits_with_status_and_review(self) -> None:
        self.wiki()
        result = self.run_script("okf-recall.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1 hit(s)", result.stdout)
        self.assertIn("no status · review current", result.stdout)
        self.assertNotIn("commit(s) on", result.stdout)

    def test_unknown_profile_fails_closed(self) -> None:
        (self.root / ".okf-profile").write_text("wikki\n")
        for script in ("okf-check.sh", "okf-recall.sh"):
            with self.subTest(script=script):
                result = self.run_script(script)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("expected 'code' or 'wiki'", result.stderr)

    def test_open_question_is_a_warning_and_the_pass_line_counts_it(self) -> None:
        state = self.bundle / "project/state.md"
        state.write_text(state.read_text().replace("- Fixture.", "- Fixture [DA VERIFICARE]."))
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("warn  1 concept(s) with an open question", result.stdout)
        self.assertIn("passed with 1 warning(s) above", result.stdout)

    def test_a_bundle_with_no_concept_fails(self) -> None:
        self.wiki()
        shutil.rmtree(self.bundle / "reference")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL  no concept in knowledge yet", result.stdout)

    def test_open_question_inside_a_fence_is_an_example_not_a_question(self) -> None:
        state = self.bundle / "project/state.md"
        state.write_text(state.read_text() + "\n## Example\n\n```\n[DA VERIFICARE] sample\n```\n")
        result = self.run_script("okf-check.sh")
        self.assertNotIn("open question", result.stdout)

    def test_a_code_bundle_with_no_concept_fails(self) -> None:
        shutil.rmtree(self.bundle / "project")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL  no concept in knowledge yet", result.stdout)

    def scaffold(self, target: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["sh", str(SCRIPTS / "okf-scaffold.sh"), *args, str(target)],
                              env=self.env, text=True, capture_output=True)

    def assert_gate_fails(self, *needles: str) -> str:
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for needle in needles:
            self.assertIn(needle, result.stdout)
        return result.stdout

    def test_a_leftover_drift_lock_fails_naming_okf_migrate_in_both_profiles(self) -> None:
        for profile in ("code", "wiki"):
            with self.subTest(profile=profile):
                if profile == "wiki":
                    self.wiki()
                (self.root / "drift.lock").write_text("version = 1\n")
                out = self.assert_gate_fails("FAIL  drift.lock found: drift is no longer used, run /okf-migrate")
                self.assertNotIn("okf gate passed", out)

    def test_a_leftover_drift_lock_at_the_root_fails_a_nested_bundle(self) -> None:
        (self.root / "docs").mkdir()
        shutil.move(str(self.bundle), self.root / "docs/knowledge")
        (self.root / "drift.lock").write_text("version = 1\n")
        result = self.run_script("okf-check.sh", "docs/knowledge")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("drift.lock found", result.stdout)

    def test_a_gate_without_drift_lock_passes_with_no_drift_on_path(self) -> None:
        self.env["PATH"] = os.pathsep.join([str(self.stub), "/usr/bin", "/bin",
                                            "/usr/sbin", "/sbin"])
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("drift", result.stdout)

    def test_scaffold_refusals_write_nothing(self) -> None:
        cases = {
            "wiki over a code profile": (("--profile", "wiki"), {".okf-profile": "code\n"}),
            "code over a wiki profile": ((), {".okf-profile": "wiki\n"}),
            "wiki into a repo with a pin": (("--profile", "wiki"), {".okf-drift-version": "v0.7.0\n"}),
        }
        for label, (args, files) in cases.items():
            with self.subTest(label):
                target = Path(tempfile.mkdtemp(dir=self.root))
                for name, text in files.items():
                    (target / name).write_text(text)
                result = self.scaffold(target, *args)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("refusing", result.stderr)
                self.assertFalse((target / "knowledge").exists(), label)
                if ".okf-profile" in files:
                    self.assertEqual((target / ".okf-profile").read_text(), files[".okf-profile"])

    def test_scaffold_rejects_a_bad_or_missing_profile_value(self) -> None:
        target = Path(tempfile.mkdtemp(dir=self.root))
        for args in (("--profile", "wikki"), ("--profile",)):
            with self.subTest(args=args):
                result = self.scaffold(target, *args) if args != ("--profile",) else \
                    subprocess.run(["sh", str(SCRIPTS / "okf-scaffold.sh"), "--profile"],
                                   env=self.env, text=True, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertFalse((target / "knowledge").exists())

    def test_scaffold_wiki_writes_the_profile_and_its_templates(self) -> None:
        target = Path(tempfile.mkdtemp(dir=self.root))
        result = self.scaffold(target, "--profile", "wiki", "--name", "W")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((target / ".okf-profile").read_text(), "wiki\n")
        for rel in ("index.md", "reference/index.md", "playbooks/index.md", "decisions/index.md"):
            self.assertTrue((target / "knowledge" / rel).is_file(), rel)
        self.assertFalse((target / "knowledge/project").exists())

    def test_scaffold_writes_no_log_and_no_state_file(self) -> None:
        for profile in ("code", "wiki"):
            with self.subTest(profile=profile):
                target = Path(tempfile.mkdtemp(dir=self.root))
                result = self.scaffold(target, "--profile", profile, "--name", "S")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                files = [p for p in (target / "knowledge").rglob("*") if p.is_file()]
                self.assertTrue(files)
                for path in files:
                    self.assertNotIn(path.stem, ("log", "state", "state-evidence"))
                    self.assertNotRegex(path.read_text(), r"state\.md|state-evidence|okf-log")

    def test_a_forced_scaffold_rerun_changes_nothing(self) -> None:
        for profile in ("code", "wiki"):
            with self.subTest(profile=profile):
                target = Path(tempfile.mkdtemp(dir=self.root))
                self.assertEqual(self.scaffold(target, "--profile", profile).returncode, 0)
                before = {p: p.read_bytes() for p in (target / "knowledge").rglob("*.md")}
                result = self.scaffold(target, "--profile", profile, "--force")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                after = {p: p.read_bytes() for p in (target / "knowledge").rglob("*.md")}
                self.assertEqual(after, before)

    def test_gate_rejects_a_nonzero_okf_validate(self) -> None:
        self.env["VALIDATE_EXIT"] = "7"
        self.assert_unusable(self.run_script("okf-check.sh"))

    def linked(self, body: str) -> None:
        """One concept whose body is `body`, listed in its index; the bundle sits in a repo
        that also holds docs/adr.md, a file outside the bundle a concept may cite."""
        self.concept("architecture/core")
        path = self.bundle / "architecture/core.md"
        path.write_text(path.read_text().replace("Body.\n", body + "\n"))
        (self.bundle / "architecture/index.md").write_text(
            "- [Second](/architecture/core.md) — Second fixture.\n")
        (self.root / "docs").mkdir(exist_ok=True)
        (self.root / "docs/adr.md").write_text("# ADR\n")

    def test_gate_accepts_the_measured_okf_version_and_warns_on_another(self) -> None:
        for line, warned in (("okf version v0.9.0 (OKF v0.3 specification)", False),
                             ("okf version v0.9.2 (OKF v0.3 specification)", False),
                             ("okf version v0.6.0 (OKF v0.2 specification)", True),
                             ("okf version v0.8.0 (OKF v0.2 specification)", True)):
            (self.stub / "okf").write_text(
                '#!/bin/sh\ncase "$1" in\nversion) echo "%s";;\n'
                'validate) cat "$FIXTURE/validate.json";;\nesac\n' % line)
            result = self.run_script("okf-check.sh")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual("measured against v0.9.0 and v0.9.2" in result.stdout, warned, line)

    def test_a_link_to_a_repository_file_outside_the_bundle_drops_okfs_findings(self) -> None:
        # okf v0.9.0 reports it as an error and loses conformance; okf v0.6.0 as a broken link.
        self.linked("See [the ADR](../../docs/adr.md#why).")
        href = "../../docs/adr.md#why"
        self.payload("validate", {
            "gate_passed": False, "is_conformant": False,
            "errors": [f'architecture/core.md: link "{href}" escapes bundle root (path traversal denied)'],
            "broken_links": [{"source_concept": "architecture/core.md", "target_href": href,
                              "reason": "path traversal denied: target escapes bundle root"}]})
        self.env["VALIDATE_EXIT"] = "1"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("escapes bundle root", result.stdout)

    def test_okf_v0_9_2s_warning_on_a_judged_path_is_dropped_and_no_other(self) -> None:
        # okf v0.9.2 passes a path that leaves the bundle, with a warning per path field.
        note = "resolves outside bundle root (treated as external per OKF v0.3 §6; not read locally)"
        self.sourced("../../docs/adr.md")
        judged = f'architecture/core.md: sources[0].resource "../../docs/adr.md" {note}'
        self.payload("validate", {"gate_passed": True, "is_conformant": True, "warnings": [judged]})
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("outside bundle root", result.stdout)
        for other in (f'architecture/core.md: superseded_by "../../docs/adr.md" {note}',
                      f'index.md: link "../docs/adr.md" {note}',
                      "architecture/core.md: concept is not listed in parent index architecture/index.md"):
            with self.subTest(other=other):
                self.payload("validate", {"gate_passed": True, "is_conformant": True,
                                          "warnings": [judged, other]})
                out = self.assert_gate_fails(f"FAIL  okf validate warning (fatal here): {other}")
                self.assertNotIn("sources[0]", out)

    def test_okfs_other_findings_still_fail_beside_a_dropped_link(self) -> None:
        self.linked("See [the ADR](../../docs/adr.md).")
        self.payload("validate", {
            "gate_passed": False, "is_conformant": False,
            "errors": ['architecture/core.md: link "../../docs/adr.md" escapes bundle root (path traversal denied)'],
            "orphans": ["architecture/core"]})
        self.env["VALIDATE_EXIT"] = "1"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("FAIL  okf validate orphan: architecture/core", result.stdout)
        self.assertIn("FAIL  okf validate: not conformant", result.stdout)

    def test_an_unlisted_okf_failure_beside_a_dropped_link_still_fails(self) -> None:
        # Value: protects=dropping okf's outside-link findings never mutes a failure okf reports elsewhere; fails_when=$only_ours ignores an unknown non-empty field or a stale count; why_new=only listed findings were tested beside a dropped link; seam=none; no_claim=fields a future okf adds with an empty value
        self.linked("See [the ADR](../../docs/adr.md).")
        error = 'architecture/core.md: link "../../docs/adr.md" escapes bundle root (path traversal denied)'
        self.env["VALIDATE_EXIT"] = "1"
        for extra in ({"new_findings": ["something okf adds later"]}, {"stale_count": 1}):
            self.payload("validate", {"gate_passed": False, "is_conformant": False,
                                      "errors": [error], "concept_count": 2, **extra})
            result = self.run_script("okf-check.sh")
            self.assertEqual(result.returncode, 1, (extra, result.stdout))
            self.assertNotIn("escapes bundle root", result.stdout)

    def test_an_encoded_slash_is_not_a_path_separator(self) -> None:
        # Value: protects=a link whose `/` is percent-encoded is judged as the dead link a reader sees; fails_when=the gate decodes %2F before splitting the path; why_new=only %20 was covered; seam=none; no_claim=none beyond protects
        # docs/adr.md exists, but `docs%2Fadr.md` is one segment naming no file.
        self.linked("See [the ADR](../../docs%2Fadr.md).")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("link ../../docs%2Fadr.md — no such file in the repository", result.stdout)

    def sourced(self, *resources: str, extra: str = "") -> None:
        """The linked() concept with these `sources` resources (block style) plus `extra`
        frontmatter lines; the repo also holds docs/adr.md."""
        self.linked("See [state](/project/state.md).")
        path = self.bundle / "architecture/core.md"
        items = "".join(f"  - resource: {r}\n" for r in resources)
        path.write_text(path.read_text().replace("---\n# Second", f"sources:\n{items}{extra}---\n# Second", 1))

    def test_an_older_format_version_fails_naming_okf_migrate(self) -> None:
        # Value: protects=a v0.2 bundle is told to run /okf-migrate and the root names the bundle; fails_when=the gate accepts okf_version 0.2 or a root without title/description; why_new=format 0.3 is new; seam=none; no_claim=none beyond protects
        (self.bundle / "index.md").write_text('---\nokf_version: "0.2"\n---\n')
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('okf_version is older than "0.3": run /okf-migrate', result.stdout)
        self.assertIn("missing title:", result.stdout)
        self.assertIn("missing description:", result.stdout)
        # Value: protects=only the root frontmatter declares the version; fails_when=the check reads the whole file again (a body line satisfies it); why_new=extension of the 0.2 case; seam=none; no_claim=none beyond protects
        (self.bundle / "index.md").write_text('---\ntitle: T\ndescription: D\n---\nokf_version: "0.3"\n')
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('missing okf_version: "0.3" in the root index frontmatter', result.stdout)

    def test_a_source_outside_the_bundle_is_relative_and_okfs_error_is_dropped(self) -> None:
        # Value: protects=a sources path relative to the concept passes, and okf v0.9.0's escape error on it is dropped; fails_when=the filter keys only links, or sources are not resolved from the concept; why_new=path fields are new; seam=none; no_claim=real okf output (stubbed JSON)
        self.sourced("../../docs/adr.md", "'/project/state.md'", "https://example.com/x", "Claude memory: a note")
        self.payload("validate", {"gate_passed": False, "is_conformant": False,
            "errors": ['architecture/core.md: sources[0].resource "../../docs/adr.md" escapes bundle root (path traversal denied)'],
            "broken_links": [{"source_concept": "architecture/core.md", "target_href": "../../docs/adr.md",
                              "reason": "path traversal denied: sources.resource escapes bundle root"}]})
        self.env["VALIDATE_EXIT"] = "1"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("unresolved", result.stdout)

    def test_a_source_from_the_repository_root_fails_and_a_missing_one_warns(self) -> None:
        # Value: protects=the v0.2 repo-root form fails with its rewrite, a source the checkout lacks only warns; fails_when=either becomes the other; why_new=path fields are new; seam=none; no_claim=submodule detection (none is made)
        self.sourced("docs/adr.md#why", "../../notes/private.md", "/project/gone.md")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("sources.resource docs/adr.md#why names a path from the repository root", result.stdout)
        self.assertIn("1 concept(s) with a sources path unresolved in this checkout", result.stdout)
        self.assertNotIn("private.md", result.stdout.split("unresolved")[0])
        self.env["OKF_VERBOSE"] = "1"
        verbose = self.run_script("okf-check.sh").stdout
        self.assertIn("architecture/core.md → ../../notes/private.md", verbose)
        self.assertIn("architecture/core.md → /project/gone.md", verbose)

    def test_a_top_level_resource_is_judged_and_a_source_leaving_the_repository_fails(self) -> None:
        # Value: protects=a top-level `resource:` resolves like a source (okf's `resource` escape error dropped) and a source that leaves the repository fails; fails_when=path_fields skips the top-level key, the filter keys it wrongly, or `leaves` is treated as ok/unresolved; why_new=only sources items and the ok/missing statuses were tested; seam=none; no_claim=real okf output (stubbed JSON)
        outside = Path(self.tmp.name).parent / f"{self.root.name}-src.md"
        outside.write_text("x\n")
        self.addCleanup(outside.unlink)
        self.sourced(f"../../../{outside.name}", extra="resource: ../../docs/adr.md\n")
        self.payload("validate", {"gate_passed": False, "is_conformant": False,
            "errors": ['architecture/core.md: resource "../../docs/adr.md" escapes bundle root (path traversal denied)']})
        self.env["VALIDATE_EXIT"] = "1"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f"architecture/core.md: sources.resource ../../../{outside.name} leaves the repository", result.stdout)
        self.assertNotIn("escapes bundle root", result.stdout)
        self.assertNotIn("unresolved", result.stdout)

    def test_okf_format_output_passes_the_gate(self) -> None:
        # Value: protects=/okf-migrate's okf-format.sh then the gate: the concept-relative rewrite (fragment kept) is the form the gate accepts; fails_when=okf-format and the gate disagree on where a path resolves from; why_new=okf-format was only tested alone; seam=none; no_claim=real okf's reading of the rewritten path
        self.sourced("docs/adr.md#why")
        before = self.run_script("okf-check.sh")
        self.assertEqual(before.returncode, 1, before.stdout)
        fmt = subprocess.run(["sh", str(SCRIPTS / "okf-format.sh"), "knowledge"],
                             cwd=self.root, text=True, capture_output=True)
        self.assertEqual(fmt.returncode, 0, fmt.stderr)
        self.assertIn("resource docs/adr.md#why -> ../../docs/adr.md#why", fmt.stdout)
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_okfs_error_on_another_field_with_the_same_href_is_kept(self) -> None:
        # Value: protects=dropping a sources finding never drops another field's finding on the same href; fails_when=the filter keys concept+href only; why_new=the field key is new; seam=none; no_claim=none beyond protects
        self.sourced("../../docs/adr.md")
        self.payload("validate", {"gate_passed": False, "is_conformant": False,
            "errors": ['architecture/core.md: executor.resource "../../docs/adr.md" escapes bundle root (path traversal denied)']})
        self.env["VALIDATE_EXIT"] = "1"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("executor.resource", result.stdout)

    def test_a_flow_style_source_is_read(self) -> None:
        # Value: protects=sources: [{resource: x}] is judged like a block list; fails_when=only block style is parsed, so okf's error survives; why_new=Codex found the gap; seam=none; no_claim=nested flow maps
        self.linked("See [state](/project/state.md).")
        path = self.bundle / "architecture/core.md"
        path.write_text(path.read_text().replace("---\n# Second", "sources: [{resource: ../../docs/adr.md}, {resource: docs/adr.md}]\n---\n# Second", 1))
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("sources.resource docs/adr.md names a path from the repository root", result.stdout)
        self.assertNotIn("../../docs/adr.md", result.stdout)

    def test_a_root_form_source_is_known_by_its_first_segment_and_a_comment_is_not_part_of_it(self) -> None:
        # Value: protects=the v0.2 form fails whether or not the checkout holds the file (a submodule not fetched), and a trailing YAML comment is not read as part of the path; fails_when=the gate needs the whole file at the root, or keeps ' # note' in the value; why_new=red team and specialist findings; seam=none; no_claim=none beyond protects
        (self.root / "sub").mkdir()
        self.sourced("sub/notes.md", "docs/adr.md  # the ADR")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("sources.resource sub/notes.md names a path from the repository root", result.stdout)
        self.assertIn("sources.resource docs/adr.md names a path from the repository root", result.stdout)

    def test_a_superseded_by_target_must_exist(self) -> None:
        # Value: protects=a superseded_by naming no concept fails on any okf version; fails_when=the gate leaves it to okf v0.9.0 alone; why_new=red team found v0.6.0 passes it; seam=none; no_claim=none beyond protects
        self.sourced("../../docs/adr.md", extra="status: deprecated\nsuperseded_by: /decisions/gone.md\n")
        result = self.run_script("okf-check.sh")
        self.assertIn("superseded_by /decisions/gone.md — no such concept in the bundle", result.stdout)

    def test_fix_check_findings_on_superseded_by_first_segment_and_quoted_comments(self) -> None:
        # Value: protects=superseded_by is read from the frontmatter only; an in-bundle path whose first segment is also a bundle folder is never taken for the root form; a quoted value's comment is YAML's; fails_when=any of the three regresses; why_new=fix-check findings; seam=none; no_claim=none beyond protects
        (self.root / "project").mkdir()        # a repo folder named like a bundle folder
        self.sourced('"docs/adr.md" # quoted', "project/gone.md")
        path = self.bundle / "architecture/core.md"
        path.write_text(path.read_text() + "\n```yaml\nsuperseded_by: /nope.md\n```\n")
        result = self.run_script("okf-check.sh")
        self.assertIn("sources.resource docs/adr.md names a path from the repository root", result.stdout)
        self.assertNotIn("/nope.md", result.stdout)
        self.assertNotIn("project/gone.md names", result.stdout)
        self.assertIn("1 concept(s) with a sources path unresolved", result.stdout)

    def test_a_crlf_root_index_still_passes(self) -> None:
        # Value: protects=a root index checked out with CRLF line endings keeps passing, as on 0.20.0; fails_when=the root frontmatter match needs LF; why_new=specialist found the regression; seam=none; no_claim=CRLF concepts (never supported)
        (self.bundle / "index.md").write_bytes(b'---\r\nokf_version: "0.3"\r\ntitle: T\r\ndescription: D\r\n---\r\n')
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_superseded_by_needs_deprecated_and_a_deprecated_decision_needs_it(self) -> None:
        # Value: protects=superseded_by only on a deprecated concept, and every deprecated decision names its successor; fails_when=either rule is dropped; why_new=OKF v0.3 field; seam=none; no_claim=successor existence (okf checks it)
        self.sourced("../../docs/adr.md", extra="x-tool:\n  resource: docs/adr.md\nsuperseded_by: /project/state.md\n")
        result = self.run_script("okf-check.sh")
        self.assertIn("superseded_by: without status: deprecated", result.stdout)
        self.assertNotIn("names a path from the repository root", result.stdout)  # x-tool's key is not a source
        (self.bundle / "decisions").mkdir()
        (self.bundle / "decisions/index.md").write_text("- [Old](/decisions/old.md) — Old fixture.\n")
        (self.bundle / "decisions/old.md").write_text(
            "---\ntype: Decision\ntitle: Old\ndescription: Old fixture.\nstatus: deprecated\n"
            "date: 2026-09-16\nlast_updated: 2026-09-16\n---\n# Old\n\n"
            "Superseded by [New](/decisions/new.md). See [state](/project/state.md).\n")
        result = self.run_script("okf-check.sh")
        self.assertIn("decisions/old.md: deprecated but no superseded_by:", result.stdout)

    def test_a_link_outside_the_bundle_must_exist_inside_the_repository(self) -> None:
        outside = Path(self.tmp.name).parent / f"{self.root.name}-sibling.md"
        outside.write_text("x\n")
        self.addCleanup(outside.unlink)
        self.linked(f"See [gone](../../docs/nope.md) and [up](../../../{outside.name}).")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("architecture/core.md: link ../../docs/nope.md — no such file in the repository", result.stdout)
        self.assertIn(f"architecture/core.md: link ../../../{outside.name} leaves the repository", result.stdout)

    def test_angle_brackets_and_a_link_in_a_code_span_fail_but_a_fence_does_not(self) -> None:
        self.linked("See [the ADR](<../../docs/adr.md>).\n\nWrite `[t](../../x.md)` "
                    "or ``a `[t](y.md)` b``.\n\n```\n[t](<z.md>)\n```")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("link destination in angle brackets, <../../docs/adr.md>", result.stdout)
        self.assertIn("link syntax inside a code span, [..](../../x.md)", result.stdout)
        self.assertIn("link syntax inside a code span, [..](y.md)", result.stdout)
        self.assertNotIn("z.md", result.stdout)
        self.assertNotIn("no such file", result.stdout)

    def test_a_status_okf_reports_twice_fails_once(self) -> None:
        finding = "project/state.md: status 'active' is not draft|stable|deprecated"
        self.payload("validate", {"gate_passed": False, "is_conformant": True,
                                  "warnings": [finding], "gate_findings": [finding]})
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(result.stdout.count(finding), 1, result.stdout)

    def test_a_link_okf_links_rewrote_with_a_space_passes_the_gate(self) -> None:
        # Value: protects=/okf-migrate Part 4 then the gate: the %20 form okf-links writes is percent-decoded and found; fails_when=percent-decoding is dropped or okf-links emits a form the gate refuses; why_new=no test fed okf-links output to the gate or used %20; seam=none; no_claim=real okf's own reading of %20
        self.linked("See [the ADR](<../../docs/a b.md>).")
        (self.root / "docs/a b.md").write_text("# ADR\n")
        rewrite = subprocess.run(["sh", str(SCRIPTS / "okf-links.sh"), "knowledge"],
                                 cwd=self.root, text=True, capture_output=True)
        self.assertEqual(rewrite.returncode, 0, rewrite.stderr)
        self.assertIn("(../../docs/a%20b.md)", (self.bundle / "architecture/core.md").read_text())
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_okfs_go_quoted_href_is_unescaped_before_it_is_dropped(self) -> None:
        # Value: protects=okf v0.9.0's %q-escaped href still matches the link the gate judged; fails_when=the \" / \\ unescape is removed or wrong; why_new=existing drop tests use hrefs with nothing to escape; seam=none; no_claim=other Go escapes such as \t or \u
        self.linked('See [the ADR](../../docs/a"b.md).')
        (self.root / 'docs/a"b.md').write_text("# ADR\n")
        self.payload("validate", {
            "gate_passed": False, "is_conformant": False,
            "errors": ['architecture/core.md: link "../../docs/a\\"b.md" escapes bundle root (path traversal denied)']})
        self.env["VALIDATE_EXIT"] = "1"
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("escapes bundle root", result.stdout)

    def test_a_lone_backtick_never_pairs_across_a_paragraph(self) -> None:
        # Value: protects=CommonMark span scope: an unmatched backtick stays literal and does not swallow a real link in the next paragraph; fails_when=code_spans stops splitting on blank lines or pairs runs of different length; why_new=the code-span test only has balanced spans; seam=none; no_claim=backslash-escaped backticks
        self.linked("A lone ` here.\n\nSee [the ADR](../../docs/adr.md) and `x`, ``y``.")
        result = self.run_script("okf-check.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("code span", result.stdout)

    def test_gate_caps_a_long_warning_list_unless_verbose(self) -> None:
        # Value: protects=a grouped list stays 8 names + a count; fails_when=the cap or OKF_VERBOSE breaks; why_new=no test had >8 concepts; seam=none
        rows = []
        for i in range(10):
            self.concept(f"architecture/c{i:02d}")
            rows.append(f"- [Second](/architecture/c{i:02d}.md) — Second fixture.")
        (self.bundle / "architecture/index.md").write_text("\n".join(rows) + "\n")
        capped = self.run_script("okf-check.sh")
        self.assertIn("10 concept(s) with empty code_refs", capped.stdout)
        self.assertIn("… and 2 more (OKF_VERBOSE=1 lists them)", capped.stdout)
        self.assertNotIn("architecture/c09.md", capped.stdout)
        self.env["OKF_VERBOSE"] = "1"
        full = self.run_script("okf-check.sh")
        self.assertIn("architecture/c09.md", full.stdout)
        self.assertNotIn("more (OKF_VERBOSE=1", full.stdout)

    def test_recall_rejects_search_failure_even_with_valid_results(self) -> None:
        self.env["SEARCH_EXIT"] = "3"
        self.assert_unusable(self.run_script("okf-recall.sh"))
        (self.root / "search.json").write_text("")
        self.assert_unusable(self.run_script("okf-recall.sh"))

    def test_recall_rejects_malformed_search(self) -> None:
        path = self.root / "search.json"
        for blob in ("", "garbage", "null", "{}", "42"):
            with self.subTest(blob=blob):
                path.write_text(blob)
                self.assert_unusable(self.run_script("okf-recall.sh"))

    def test_recall_accepts_genuine_empty_search(self) -> None:
        self.payload("search", [])
        result = self.run_script("okf-recall.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no concept", result.stdout)

    def test_large_json_stays_out_of_argv_and_temp_files_are_cleaned(self) -> None:
        # Model Linux's argument limit even on macOS, where the old implementation
        # otherwise passes. On Linux the kernel enforces it before this wrapper runs.
        perl = shutil.which("perl")
        self.assertIsNotNone(perl)
        guard = self.stub / "perl"
        guard.write_text('#!/bin/sh\nfor arg do\n[ "${#arg}" -lt 131072 ] || exit 126\ndone\nexec ' + shlex.quote(perl) + ' "$@"\n')
        guard.chmod(0o755)
        self.payload("search", [{"concept_id": "project/state", "description": "x" * 300000, "score": 1}])
        for script in ("okf-check.sh", "okf-recall.sh"):
            with self.subTest(script=script):
                result = self.run_script(script)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(list(self.root.glob("okf-check.*")), [])
                self.assertEqual(list(self.root.glob("okf-recall.*")), [])


class TidyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="okf-tidy-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        bundle = self.root / "knowledge"
        bundle.mkdir()
        (bundle / "index.md").write_text(
            '---\nokf_version: "0.3"\ntitle: Fixture\ndescription: Fixture bundle.\n---\n'
            "- [Fixture](/concept.md) — Fixture concept.\n"
        )
        (bundle / "concept.md").write_text(
            "---\n"
            "type: Reference\n"
            "title: Fixture\n"
            "description: Fixture concept.\n"
            "last_updated: 2026-09-16\n"
            "code_refs:\n"
            "  - src/lib.rs\n"
            "---\n"
            "# Fixture\n\nA fixture concept.\n"
        )
        (self.root / "src").mkdir()
        (self.root / "src/lib.rs").write_text("pub fn fixture() {}\n")

        self.stub = self.root / "bin"
        self.stub.mkdir()
        (self.stub / "okf").write_text(
            '#!/bin/sh\n'
            'case "$1" in\n'
            'version) echo "okf v0.9.0" ;;\n'
            'validate) cat "$OKF_VALIDATE_JSON" ;;\n'
            '*) exit 2 ;;\n'
            'esac\n'
        )
        (self.stub / "okf").chmod(0o755)

        self.validate_json = self.root / "validate.json"
        self.validate_json.write_text(json.dumps({"gate_passed": True, "is_conformant": True}))
        self.env = dict(
            os.environ,
            OKF_VALIDATE_JSON=str(self.validate_json),
            PATH=str(self.stub) + os.pathsep + os.environ["PATH"],
            TMPDIR=str(self.root),
            **GIT_ID,
        )
        self.env.pop("OKF_DRIFT_ROOT", None)
        self.env.pop("OKF_DRIFT_SHIM", None)
        if os.environ.get("OKF_SELFTEST_PINNED") == "1":
            self.env["XDG_CACHE_HOME"] = str(pin_scripts(self.root, (
                "okf-check.sh", "okf-recall.sh", "okf-tidy.sh")))
        subprocess.run(["git", "add", "."], cwd=self.root, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def run_script(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        if os.environ.get("OKF_SELFTEST_PINNED") == "1":
            command = ["sh", str(SCRIPTS / "okf-shim.sh"), "--repo-root", str(self.root), script]
        else:
            command = [str(SCRIPTS / script)]
        return subprocess.run(command + list(args), cwd=self.root, env=self.env,
                              text=True, capture_output=True)

    def test_tidy_handles_spaces_and_non_ascii_names(self) -> None:
        # Value: protects=dates and rows for café.md, no repeated row for a spaced name; fails_when=git status quoting or byte paths return; why_new=fixture names were ASCII; seam=none
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base"],
                       cwd=self.root, check=True)
        bundle = self.root / "knowledge"
        for name, title in (("café.md", "Café"), ("my note.md", "Note")):
            (bundle / name).write_text(f"---\ntype: Reference\ntitle: {title}\ndescription: {title} d.\n"
                                       "last_updated: 2026-01-01\n---\n# T\n")
        today = subprocess.run(["date", "+%F"], text=True, capture_output=True).stdout.strip()
        first = self.run_script("okf-tidy.sh", "./knowledge")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertIn(f"last_updated: {today}", (bundle / "café.md").read_text())
        self.assertIn(f"last_updated: {today}", (bundle / "my note.md").read_text())
        self.assertIn("- [Café](/café.md) - Café d.", (bundle / "index.md").read_text())
        self.assertIn("skipped       my note.md", first.stdout)
        before = (bundle / "index.md").read_text()
        again = self.run_script("okf-tidy.sh", "knowledge")
        self.assertEqual((bundle / "index.md").read_text(), before)
        self.assertIn("nothing to do", again.stdout)

    def test_tidy_syncs_index_rows_and_dates_what_changed(self) -> None:
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base"],
                       cwd=self.root, check=True)
        bundle = self.root / "knowledge"
        index = bundle / "index.md"
        index.write_text(index.read_text().replace("— Fixture concept.", "— an old description"))
        (bundle / "second.md").write_text("---\ntype: Reference\ntitle: Second one\n"
                                          "description: The second.\nlast_updated: 2026-01-01\n---\n# Second\n")
        result = self.run_script("okf-tidy.sh", "knowledge")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        today = subprocess.run(["date", "+%F"], text=True, capture_output=True).stdout.strip()
        text = index.read_text()
        # A row keeps the dash it has; a new row takes OKF's hyphen.
        self.assertIn("- [Fixture](/concept.md) — Fixture concept.\n- [Second one](/second.md) - The second.", text)
        self.assertIn(f"last_updated: {today}", (bundle / "second.md").read_text())
        self.assertIn("last_updated: 2026-09-16", (bundle / "concept.md").read_text())
        again = self.run_script("okf-tidy.sh", "knowledge")
        self.assertIn("nothing to do", again.stdout)
        gate = self.run_script("okf-check.sh", "knowledge")
        self.assertNotIn("carries a description", gate.stdout)
        self.assertNotIn("not listed in", gate.stdout)

    def test_tidy_keeps_a_row_okf_create_wrote(self) -> None:
        # Value: protects=tidy sees `* [T](file.md) - d` as the concept's row, syncs it in place and adds no second one; fails_when=the form is not read; why_new=only the root-relative long dash row was; seam=none
        bundle = self.root / "knowledge"
        index = bundle / "index.md"
        head = index.read_text().split("- [Fixture]")[0]
        index.write_text(head + "* [Fixture](concept.md) - an old description\n")
        result = self.run_script("okf-tidy.sh", "knowledge")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(index.read_text(), head + "* [Fixture](concept.md) - Fixture concept.\n")


class LinksTests(unittest.TestCase):
    def test_angle_destinations_are_rewritten_in_concepts_only_and_once(self) -> None:
        # Value (extended): protects=a dot-directory (tool state) and a double-backtick span holding a single one stay untouched; fails_when=the dot-dir prune or the exact-run span match breaks; why_new=only log dirs and single-backtick spans were covered; seam=none; no_claim=a span split across paragraphs
        with tempfile.TemporaryDirectory(prefix="okf-links-") as tmp:
            bundle = Path(tmp) / "knowledge"
            (bundle / "a").mkdir(parents=True)
            (bundle / "log/2026-11-23-x-abcd").mkdir(parents=True)
            (bundle / ".ingestor").mkdir()
            concept = ("---\ntype: Note\n---\nSee [ADR](<../../docs/a b.md>) and "
                       "[x](<x.md#h>).\n\nShow `[t](<keep.md>)` as code, "
                       "``a `[t](<keep2.md>)` b`` too.\n\n"
                       "```\n[t](<fenced.md>)\n```\n")
            (bundle / "a/y.md").write_text(concept)
            untouched = {"index.md": "- [Y](<a/y.md>) — y.\n", "log.md": "[t](<l.md>)\n",
                         "log/2026-11-23-x-abcd/log.md": "[t](<e.md>)\n",
                         ".ingestor/state.md": "[t](<s.md>)\n"}
            for rel, text in untouched.items():
                (bundle / rel).write_text(text)
            run = lambda: subprocess.run(["sh", str(SCRIPTS / "okf-links.sh"), "knowledge"],
                                         cwd=tmp, text=True, capture_output=True)
            first = run()
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("knowledge/a/y.md: 2 link(s) rewritten", first.stdout)
            self.assertEqual((bundle / "a/y.md").read_text(), concept
                             .replace("(<../../docs/a b.md>)", "(../../docs/a%20b.md)")
                             .replace("(<x.md#h>)", "(x.md#h)"))
            for rel, text in untouched.items():
                self.assertEqual((bundle / rel).read_text(), text, rel)
            second = run()
            self.assertEqual((second.returncode, second.stdout), (0, ""))

    def test_a_concept_folder_named_log_and_a_lone_backtick_do_not_hide_a_link(self) -> None:
        # Value: protects=okf-links.sh rewrites every link the gate refuses; fails_when=it prunes any folder named log, or pairs a lone backtick across a paragraph; why_new=only the bundle's own log/ and same-paragraph spans were covered; seam=none; no_claim=none beyond protects
        with tempfile.TemporaryDirectory(prefix="okf-links-") as tmp:
            bundle = Path(tmp) / "knowledge"
            (bundle / "architecture/log").mkdir(parents=True)
            (bundle / "architecture/log/audit.md").write_text("---\ntype: Note\n---\nSee [t](<../../../a.md>).\n")
            (bundle / "b.md").write_text("---\ntype: Note\n---\nA lone ` here.\n\nSee [t](<../a.md>) and `x`.\n")
            result = subprocess.run(["sh", str(SCRIPTS / "okf-links.sh"), "knowledge"],
                                    cwd=tmp, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("](../../../a.md)", (bundle / "architecture/log/audit.md").read_text())
            self.assertIn("](../a.md)", (bundle / "b.md").read_text())

    def test_spaces_and_parentheses_are_percent_encoded(self) -> None:
        # Value: protects=okf-links.sh writes a destination the gate resolves to the same file; fails_when=only spaces are encoded, so a ")" ends the link early; why_new=no test had a parenthesis in a path; seam=none; no_claim=other reserved characters
        with tempfile.TemporaryDirectory(prefix="okf-links-") as tmp:
            bundle = Path(tmp) / "knowledge"
            bundle.mkdir()
            (Path(tmp) / "docs").mkdir()
            (Path(tmp) / "docs/a (b).md").write_text("# A\n")
            (bundle / "c.md").write_text("---\ntype: Note\n---\nSee [t](<../docs/a (b).md>).\n")
            subprocess.run(["sh", str(SCRIPTS / "okf-links.sh"), "knowledge"], cwd=tmp, check=True,
                           capture_output=True)
            self.assertIn("](../docs/a%20%28b%29.md)", (bundle / "c.md").read_text())

    def test_a_trailing_slash_and_a_symlinked_concept(self) -> None:
        # Value: protects=log entries stay untouched however the bundle is named, and a symlinked concept keeps its link while its target is rewritten; fails_when=the log prune compares the raw argument, or the rename replaces the link; why_new=no test passed knowledge/ or had a symlinked concept; seam=none; no_claim=a link pointing outside the repository
        with tempfile.TemporaryDirectory(prefix="okf-links-") as tmp:
            bundle = Path(tmp) / "knowledge"
            (bundle / "log/2026-11-23-x-abcd").mkdir(parents=True)
            entry = bundle / "log/2026-11-23-x-abcd/note.md"  # not log.md: only the folder prune spares it
            entry.write_text("[t](<e.md>)\n")
            (bundle / "real.md").write_text("---\ntype: Note\n---\nSee [t](<a b.md>).\n")
            (bundle / "linked.md").symlink_to("real.md")
            result = subprocess.run(["sh", str(SCRIPTS / "okf-links.sh"), "knowledge/"],
                                    cwd=tmp, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(entry.read_text(), "[t](<e.md>)\n")
            self.assertTrue((bundle / "linked.md").is_symlink())
            self.assertIn("](a%20b.md)", (bundle / "real.md").read_text())


class FormatTests(unittest.TestCase):
    def test_okf_format_moves_a_bundle_to_0_3_once(self) -> None:
        # Value: protects=okf-format.sh sets 0.3, makes repo-root sources concept-relative (fragment and %20 kept), adds superseded_by, and touches nothing else; fails_when=it rewrites an extension key, a URL, a descriptor or a resolving path, or is not idempotent; why_new=new script; seam=none; no_claim=flow-style lists (left to the gate)
        with tempfile.TemporaryDirectory(prefix="okf-format-") as tmp:
            root = Path(tmp)
            bundle = root / "knowledge"
            (bundle / "decisions").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "docs/a b.md").write_text("x\n")
            (root / "GLOSSARY.md").write_text("x\n")
            (bundle / "index.md").write_text('---\nokf_version: "0.2"\n---\n# K\n')
            decision = ("---\ntype: Decision\nstatus: deprecated\nsources:\n"
                        "- resource: GLOSSARY.md#terms\n- resource: \"docs/a%20b.md\"\n"
                        "- resource: https://example.com/GLOSSARY.md\n- resource: Claude memory: x\n"
                        "- resource: ../../GLOSSARY.md\nx-tool:\n  resource: GLOSSARY.md\n---\n"
                        "# Old\n\nSuperseded by [New](/decisions/new.md).\n")
            (bundle / "decisions/old.md").write_text(decision)
            run = lambda: subprocess.run(["sh", str(SCRIPTS / "okf-format.sh"), "knowledge"],
                                         cwd=tmp, text=True, capture_output=True)
            first = run()
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn('okf_version: "0.3"', (bundle / "index.md").read_text())
            self.assertIn("no title: yet", first.stdout)
            text = (bundle / "decisions/old.md").read_text()
            self.assertIn("- resource: ../../GLOSSARY.md#terms\n", text)
            self.assertIn('- resource: "../../docs/a%20b.md"\n', text)
            self.assertIn("- resource: https://example.com/GLOSSARY.md\n", text)
            self.assertIn("- resource: Claude memory: x\n", text)
            self.assertIn("x-tool:\n  resource: GLOSSARY.md\n", text)
            self.assertIn("status: deprecated\nsuperseded_by: /decisions/new.md\n", text)
            second = run()
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertNotIn("->", second.stdout)
            self.assertEqual((bundle / "decisions/old.md").read_text(), text)

    def test_okf_format_gives_index_rows_the_hyphen_once(self) -> None:
        # Value: protects=/okf-migrate's conversion touches only the separator of a real index row; fails_when=it rewrites a description, an example in a fence or a comment, a concept's body, an outside link or the log archive, or is not idempotent; why_new=new conversion; seam=none
        with tempfile.TemporaryDirectory(prefix="okf-format-") as tmp:
            bundle = Path(tmp) / "knowledge"
            (bundle / "a").mkdir(parents=True)
            (bundle / "log/x").mkdir(parents=True)
            root = ('---\nokf_version: "0.3"\ntitle: T\ndescription: D\n---\n'
                    "- [A](/a/index.md) \u2014 One \u2014 two.\n")
            rows = ("```markdown\n- [E](/a/x.md) \u2014 example\n```\n<!--\n- [E](/a/x.md) \u2014 example\n-->\n"
                    "- [X](/a/x.md) \u2014 X d \u2014 e.\n* [X](x.md) \u2014 X d.\n- [Out](../../docs/n.md) \u2014 notes\n")
            concept = "---\ntype: Reference\ndescription: X d.\n---\n- [A](/a/x.md) \u2014 when to follow it\n"
            (bundle / "index.md").write_text(root)
            (bundle / "a/index.md").write_text(rows)
            (bundle / "a/x.md").write_text(concept)
            (bundle / "log/x/index.md").write_text("- [X](/a/x.md) \u2014 X d.\n")
            run = lambda: subprocess.run(["sh", str(SCRIPTS / "okf-format.sh"), "knowledge"],
                                         cwd=tmp, text=True, capture_output=True)
            first = run()
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("a/index.md: 2 index row(s)", first.stdout)
            self.assertEqual((bundle / "index.md").read_text(), root.replace(") \u2014 One", ") - One"))
            self.assertEqual((bundle / "a/index.md").read_text(),
                             rows.replace("- [X](/a/x.md) \u2014", "- [X](/a/x.md) -").replace("* [X](x.md) \u2014", "* [X](x.md) -"))
            self.assertEqual((bundle / "a/x.md").read_text(), concept)
            self.assertIn("\u2014", (bundle / "log/x/index.md").read_text())
            self.assertEqual(run().stdout, "")

    def test_okf_format_adds_okf_version_to_a_root_without_it(self) -> None:
        # Value: protects=a root index with no frontmatter, or frontmatter without okf_version, gets okf_version "0.3" in the frontmatter, other keys kept; fails_when=either branch (prepend line / wrap in frontmatter) breaks; why_new=only a root that already declared 0.2 was tested; seam=none; no_claim=none beyond protects
        for before, after in (("# K\n", '---\nokf_version: "0.3"\n---\n# K\n'),
                              ("---\ntitle: T\n---\n# K\n", '---\nokf_version: "0.3"\ntitle: T\n---\n# K\n')):
            with tempfile.TemporaryDirectory(prefix="okf-format-") as tmp:
                bundle = Path(tmp) / "knowledge"
                bundle.mkdir()
                (bundle / "index.md").write_text(before)
                result = subprocess.run(["sh", str(SCRIPTS / "okf-format.sh"), "knowledge"],
                                        cwd=tmp, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((bundle / "index.md").read_text(), after, before)

    def test_okf_format_refuses_a_root_it_cannot_read_and_keeps_comments(self) -> None:
        # Value: protects=okf-format.sh never stacks a second frontmatter on a CRLF or malformed root, rewrites a source whose file the checkout lacks but whose first segment exists, and keeps a trailing comment; fails_when=any of the three regresses; why_new=specialist and red team findings; seam=none; no_claim=CRLF concepts (skipped)
        with tempfile.TemporaryDirectory(prefix="okf-format-") as tmp:
            root = Path(tmp)
            bundle = root / "knowledge"
            (bundle / "a").mkdir(parents=True)
            (root / "sub").mkdir()
            (bundle / "index.md").write_bytes(b'---\r\nokf_version: "0.2"\r\ntitle: T\r\n---\r\n')
            run = lambda: subprocess.run(["sh", str(SCRIPTS / "okf-format.sh"), "knowledge"],
                                         cwd=tmp, text=True, capture_output=True)
            refused = run()
            self.assertEqual(refused.returncode, 2, refused.stdout)
            self.assertIn("line endings", refused.stderr)
            self.assertTrue((bundle / "index.md").read_bytes().startswith(b'---\r\nokf_version: "0.2"'))
            (bundle / "index.md").write_text('---\nokf_version: "0.2"\ntitle: T\ndescription: D\n---\n')
            (bundle / "a/x.md").write_text("---\ntype: Note\nsources:\n- resource: sub/n.md  # minutes\n---\n# X\n")
            done = run()
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("- resource: ../../sub/n.md  # minutes\n", (bundle / "a/x.md").read_text())

    def test_okf_format_never_writes_through_a_link_leaving_the_repository(self) -> None:
        # Value: protects=a symlinked concept pointing outside the repository is left alone; fails_when=spew follows the link out of the repo; why_new=Codex found the gap; seam=none; no_claim=none beyond protects
        with tempfile.TemporaryDirectory(prefix="okf-format-") as tmp, \
             tempfile.TemporaryDirectory(prefix="okf-format-out-") as out:
            root = Path(tmp)
            bundle = root / "knowledge"
            bundle.mkdir()
            (root / "GLOSSARY.md").write_text("x\n")
            (bundle / "index.md").write_text('---\nokf_version: "0.3"\ntitle: T\ndescription: D\n---\n')
            target = Path(out) / "c.md"
            target.write_text("---\ntype: Note\nsources:\n- resource: GLOSSARY.md\n---\n# C\n")
            (bundle / "c.md").symlink_to(target)
            result = subprocess.run(["sh", str(SCRIPTS / "okf-format.sh"), "knowledge"],
                                    cwd=tmp, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("links outside the repository", result.stderr)
            self.assertIn("- resource: GLOSSARY.md\n", target.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
