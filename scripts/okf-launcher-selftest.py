#!/usr/bin/env python3
"""Offline launcher contracts; fixture releases exercise the public shell boundary."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parent.parent


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="okf-launcher-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.repo = self.base / "consumer with spaces"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.release = self.base / "release"
        self.release.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, XDG_CACHE_HOME=str(self.base / "cache"),
                        FIXTURE_RELEASE=str(self.release), PATH=f"{self.bin}:{os.environ['PATH']}")
        self.env.pop("OKF_DRIFT_ROOT", None)
        self.script("curl", '''#!/bin/sh
while [ "$#" -gt 0 ]; do
 case "$1" in -o) out=$2; shift 2;; https:*) url=$1; shift;; *) shift;; esac
done
cp "$FIXTURE_RELEASE/${url##*/}" "$out"
''', self.bin)
        self.script("gh", "#!/bin/sh\nexit 1\n", self.bin)
        for name in ("okf-check.sh", "okf-recall.sh"):
            self.script(name, '#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\nexit "${FIXTURE_STATUS:-0}"\n')
        (self.release / "okf-shim.sh").write_bytes((SOURCE / "scripts/okf-shim.sh").read_bytes())
        self.pin()

    def script(self, name, text, directory=None):
        path = (directory or self.release) / name
        path.write_text(text)
        path.chmod(0o755)
        return path

    def pin(self, tag="v0.7.0"):
        sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                       for p in sorted(self.release.iterdir()) if p.name != "SHA256SUMS")
        (self.release / "SHA256SUMS").write_text(sums)
        (self.repo / ".okf-drift-version").write_text(tag + "\n" + sums)

    def run_shim(self, *args, cwd=None, env=None, launcher=None):
        return subprocess.run(["sh", str(launcher or SOURCE / "scripts/okf-shim.sh"), *args],
                              cwd=cwd or self.base, env=env or self.env, text=True, capture_output=True)


class Launcher(Fixture):
    def test_explicit_root_without_consumer_scripts(self):
        result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh", "knowledge", "two words")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [str(self.repo.resolve()), "knowledge", "two words"])
        self.assertFalse((self.repo / "scripts").exists())

    def test_git_subdirectory_and_explicit_root_precedence(self):
        sub = self.repo / "nested"
        sub.mkdir()
        result = self.run_shim("okf-recall.sh", "a phrase", cwd=sub)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [str(self.repo.resolve()), "a phrase"])
        other = self.base / "other"
        other.mkdir()
        (other / ".okf-drift-version").write_bytes((self.repo / ".okf-drift-version").read_bytes())
        result = self.run_shim("--repo-root", str(other), "okf-check.sh", cwd=sub)
        self.assertEqual(result.stdout.strip(), str(other.resolve()))

    def test_legacy_position_and_exit_status(self):
        scripts = self.repo / "scripts"
        scripts.mkdir()
        shim = scripts / "okf-shim.sh"
        shim.write_bytes((SOURCE / "scripts/okf-shim.sh").read_bytes())
        result = self.run_shim("okf-check.sh", "knowledge", launcher=shim,
                               env=dict(self.env, FIXTURE_STATUS="17"))
        self.assertEqual(result.returncode, 17, result.stderr)
        self.assertEqual(result.stdout.splitlines()[0], str(self.repo.resolve()))

    def test_bad_requested_digest_never_executes(self):
        path = self.repo / ".okf-drift-version"
        original = path.read_text()
        line = next(x for x in original.splitlines() if x.endswith("  okf-check.sh"))
        for replacement in (line + "\n" + line, "bad  okf-check.sh", "", line + " extra"):
            with self.subTest(replacement=replacement):
                path.write_text(original.replace(line, replacement))
                result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_invalid_tag_is_rejected(self):
        self.pin("../../escape")
        result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_concurrent_worktrees_share_only_complete_cache_entries(self):
        other = self.base / "second worktree"
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "--allow-empty", "-qm", "fixture"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "--detach", str(other)], check=True,
                       capture_output=True)
        (other / ".okf-drift-version").write_bytes((self.repo / ".okf-drift-version").read_bytes())
        roots = [self.repo, other] * 3
        processes = [subprocess.Popen(["sh", str(SOURCE / "scripts/okf-shim.sh"), "--repo-root", str(root), "okf-check.sh", "two words"],
                                      env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                     for root in roots]
        for root, process in zip(roots, processes):
            out, err = process.communicate(timeout=20)
            self.assertEqual(process.returncode, 0, err)
            self.assertEqual(out.splitlines(), [str(root.resolve()), "two words"])
        cache = self.base / "cache/okf-drift/v0.7.0"
        self.assertEqual([p.name for p in cache.iterdir()], ["okf-check.sh"])
        self.assertEqual((cache / "okf-check.sh").read_bytes(), (self.release / "okf-check.sh").read_bytes())

    def test_download_empty_wrong_digest_and_missing_hash_tool(self):
        args = ("--repo-root", str(self.repo), "okf-check.sh")
        for contents in ("", "#!/bin/sh\\necho UNVERIFIED\\n"):
            (self.release / "okf-check.sh").write_text(contents)
            result = self.run_shim(*args)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn("UNVERIFIED", result.stdout)
            self.assertFalse((self.base / "cache/okf-drift/v0.7.0/okf-check.sh").exists())
        isolated = self.base / "minimal-bin"
        isolated.mkdir()
        import shutil
        for name in ("sed", "grep", "awk"):
            (isolated / name).symlink_to(shutil.which(name))
        result = subprocess.run(["/bin/sh", str(SOURCE / "scripts/okf-shim.sh"), *args],
                                env=dict(self.env, PATH=str(isolated)), text=True, capture_output=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("neither shasum nor sha256sum", result.stderr)

    def test_missing_pin_and_unrelated_cwd_fail_closed(self):
        result = self.run_shim("okf-check.sh")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("no Git root", result.stderr)
        (self.repo / ".okf-drift-version").unlink()
        result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("missing", result.stderr)

    def test_cache_corruption_and_download_failure(self):
        args = ("--repo-root", str(self.repo), "okf-check.sh")
        self.assertEqual(self.run_shim(*args).returncode, 0)
        cached = self.base / "cache/okf-drift/v0.7.0/okf-check.sh"
        cached.write_text("#!/bin/sh\nexit 0\n")
        self.assertEqual(self.run_shim(*args).returncode, 2)
        cached.unlink()
        (self.release / "okf-check.sh").unlink()
        self.assertEqual(self.run_shim(*args).returncode, 2)
        self.assertFalse(cached.exists())

    def test_explicit_root_refuses_old_pin_without_upgrading(self):
        self.pin("v0.6.2")
        before = (self.repo / ".okf-drift-version").read_bytes()
        result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("v0.7.0", result.stderr)
        self.assertEqual((self.repo / ".okf-drift-version").read_bytes(), before)

    def test_visible_development_override(self):
        dev = self.base / "dev"
        (dev / "scripts").mkdir(parents=True)
        self.script("okf-check.sh", '#!/bin/sh\npwd\n', dev / "scripts")
        (self.repo / ".okf-drift-version").unlink()
        result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh",
                               env=dict(self.env, OKF_DRIFT_ROOT=str(dev)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("development override", result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.repo.resolve()))

    def ci(self):
        text = (SOURCE / "skills/okf-setup/templates/knowledge.yml").read_text()
        if "      - name: pinned runtime gate\n        run: |\n" in text:
            body = text.split("      - name: pinned runtime gate\n        run: |\n", 1)[1]
            command = "\n".join(line[10:] for line in body.splitlines())
        else:
            command = "scripts/okf-check.sh knowledge"
        return subprocess.run(["sh", "-c", command], cwd=self.repo, env=dict(self.env, OKF_DRIFT_ROOT="/must/not/be/used"),
                              text=True, capture_output=True)

    def test_ci_bootstrap_without_plugin_or_consumer_scripts(self):
        result = self.ci()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [str(self.repo.resolve()), "knowledge"])
        self.assertFalse((self.repo / "scripts").exists())
        (self.release / "okf-shim.sh").write_text("#!/bin/sh\necho UNVERIFIED\n")
        result = self.ci()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("UNVERIFIED", result.stdout)

    def test_newer_plugin_does_not_replace_pinned_runtime(self):
        plugin = self.base / "new plugin"
        (plugin / "scripts").mkdir(parents=True)
        (plugin / "VERSION").write_text("9.0.0\n")
        launcher = plugin / "scripts/okf-shim.sh"
        launcher.write_bytes((SOURCE / "scripts/okf-shim.sh").read_bytes())
        self.script("okf-check.sh", '#!/bin/sh\necho UNPINNED\n', plugin / "scripts")
        result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh", "knowledge", launcher=launcher)
        ci = self.ci()
        self.assertEqual(result.returncode, ci.returncode, result.stderr + ci.stderr)
        self.assertEqual(result.stdout, ci.stdout)
        self.assertNotIn("UNPINNED", result.stdout)

    def installed(self, version, manifest=True):
        """A plugin install: the launcher beside VERSION and the plugin manifest."""
        plugin = self.base / f"installed {version}"
        (plugin / "scripts").mkdir(parents=True)
        (plugin / "VERSION").write_text(version + "\n")
        if manifest:
            (plugin / ".claude-plugin").mkdir()
            (plugin / ".claude-plugin/plugin.json").write_text(f'{{"name": "okf-drift", "version": "{version}"}}\n')
        launcher = plugin / "scripts/okf-shim.sh"
        launcher.write_bytes((SOURCE / "scripts/okf-shim.sh").read_bytes())
        return launcher

    UPGRADE = "okf-drift 0.10.2 is installed; this repository pins v0.7.0. The user can run /okf-migrate to upgrade."

    def test_newer_installed_plugin_prints_the_upgrade_notice_and_changes_nothing(self):
        launcher = self.installed("0.10.2")
        pin = (self.repo / ".okf-drift-version").read_bytes()
        for status in ("0", "1"):
            env = dict(self.env, FIXTURE_STATUS=status)
            pinned = self.run_shim("--repo-root", str(self.repo), "okf-check.sh", "knowledge", env=env)
            result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh", "knowledge", env=env, launcher=launcher)
            self.assertEqual(result.returncode, pinned.returncode, result.stderr)
            self.assertEqual(result.stdout, pinned.stdout)
            self.assertIn(self.UPGRADE, result.stderr.splitlines())
            recall = self.run_shim("--repo-root", str(self.repo), "okf-recall.sh", "terms", "knowledge",
                                   env=env, launcher=launcher)
            self.assertIn(self.UPGRADE, recall.stderr.splitlines())
            # A relative launcher path still finds its plugin after entering the consumer.
            relative = subprocess.run(["sh", "scripts/okf-shim.sh", "--repo-root", str(self.repo), "okf-check.sh"],
                                      cwd=launcher.parent.parent, env=env, text=True, capture_output=True)
            self.assertIn(self.UPGRADE, relative.stderr.splitlines())
        self.assertEqual((self.repo / ".okf-drift-version").read_bytes(), pin)

    def test_no_upgrade_notice_at_or_below_the_pin_or_outside_a_plugin(self):
        cases = [("0.7.0", True), ("0.6.9", True), ("10.0.0", False)]
        for version, manifest in cases:
            with self.subTest(version=version, manifest=manifest):
                launcher = self.installed(version, manifest)
                result = self.run_shim("--repo-root", str(self.repo), "okf-check.sh", "knowledge", launcher=launcher)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("/okf-migrate", result.stderr)
        self.assertNotIn("/okf-migrate", self.ci().stderr)

    def test_ci_rejects_missing_duplicate_malformed_shim_hash_and_asset(self):
        pin = self.repo / ".okf-drift-version"
        original = pin.read_text()
        line = next(x for x in original.splitlines() if x.endswith("  okf-shim.sh"))
        for replacement in ("", line + "\n" + line, "bad  okf-shim.sh"):
            pin.write_text(original.replace(line, replacement))
            result = self.ci()
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, "")
        pin.write_text(original)
        (self.release / "okf-shim.sh").unlink()
        self.assertNotEqual(self.ci().returncode, 0)

    def test_ci_refuses_pre_root_aware_pin(self):
        self.pin("v0.6.2")
        result = self.ci()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("v0.7.0", result.stderr)

    def test_runtime_skill_uses_host_directory_without_implicit_environment(self):
        skill = SOURCE / "skills/okf-runtime/SKILL.md"
        self.assertTrue(skill.exists(), "model-invocable runtime skill is missing")
        text = skill.read_text()
        self.assertNotIn("disable-model-invocation: true", text)
        code = text.split("```sh\n", 1)[1].split("```", 1)[0]
        code = code.replace("<host-supplied absolute skill directory>", str(skill.parent))
        code = code.replace("<absolute consumer root>", str(self.repo))
        env = dict(self.env)
        env.pop("CLAUDE_PLUGIN_ROOT", None)
        result = subprocess.run(["sh", "-c", code], cwd=self.base, env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [str(self.repo.resolve()), "knowledge"])
        write = (SOURCE / "skills/okf-write/SKILL.md").read_text()
        self.assertNotIn("disable-model-invocation: true", write)
        self.assertNotIn("MANUAL TRIGGER ONLY", write)
        for name in ("read", "setup", "migrate"):
            manual = (SOURCE / f"skills/okf-{name}/SKILL.md").read_text()
            self.assertIn(f"MANUAL TRIGGER ONLY: invoke only when the user types /okf-{name}.", manual)
            self.assertIn("disable-model-invocation: true", manual)

    def test_skill_templates_have_no_consumer_wrapper_commands(self):
        for path in (SOURCE / "skills").rglob("*.md"):
            text = path.read_text()
            for name in ("okf-check", "okf-recall"):
                self.assertNotIn(f"scripts/{name}.sh", text, str(path))

    def test_pin_rejects_missing_duplicate_or_malformed_required_hash(self):
        sums = (self.release / "SHA256SUMS").read_text()
        before = (self.repo / ".okf-drift-version").read_bytes()
        for name in ("okf-check.sh", "okf-recall.sh", "okf-shim.sh"):
            line = next(x for x in sums.splitlines() if x.endswith("  " + name))
            for replacement in ("", line + "\n" + line, "bad  " + name):
                with self.subTest(name=name, replacement=replacement):
                    (self.release / "SHA256SUMS").write_text(sums.replace(line, replacement))
                    result = subprocess.run(["sh", str(SOURCE / "scripts/okf-pin.sh"), "v0.7.0", str(self.repo)],
                                            env=self.env, text=True, capture_output=True)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual((self.repo / ".okf-drift-version").read_bytes(), before)


class Integration(Fixture):
    def setUp(self):
        super().setUp()
        self.pin("v0.23.0")   # the oldest pin the current templates work with

    def integrate(self, *args):
        return subprocess.run(["python3", str(SOURCE / "scripts/okf-integrate.py"),
                               "--repo-root", str(self.repo), *args], env=self.env,
                              text=True, capture_output=True)

    def historic(self, tag, path):
        return subprocess.check_output(["git", "-C", str(SOURCE), "show", f"{tag}:{path}"])

    def legacy(self):
        scripts = self.repo / "scripts"
        scripts.mkdir()
        (scripts / "okf-shim.sh").write_bytes(self.historic("v0.5.1", "scripts/okf-shim.sh"))
        for name in ("okf-check", "okf-recall"):
            (scripts / f"{name}.sh").write_text(
                f'#!/bin/sh\n# {name}.sh from alvistar/okf-drift at the tag in .okf-drift-version — see scripts/okf-shim.sh.\n'
                f'exec "$(dirname "$0")/okf-shim.sh" {name}.sh "$@"\n')
        (scripts / "mine.sh").write_text("do not touch\n")
        workflows = self.repo / ".github/workflows"
        workflows.mkdir(parents=True)
        (workflows / "knowledge.yml").write_bytes(self.historic("v0.6.2", "skills/okf-setup/templates/knowledge.yml"))
        old = self.historic("v0.6.2", "skills/okf-setup/templates/CLAUDE-knowledge-section.md").decode()
        old = old.replace("At the start of every session read", "First read docs/HANDOVER.md, then read")
        (self.repo / "CLAUDE.md").write_text("# Identity\nRead docs/HANDOVER.md first.\n\n" + old + "\n## Other\nKeep this.\n")
        (self.repo / "knowledge").mkdir()
        (self.repo / "knowledge/index.md").write_text('Historical command: scripts/okf-recall.sh "terms"\n')

    def snapshot(self):
        return {str(p.relative_to(self.repo)): ("symlink", os.readlink(p)) if p.is_symlink() else p.read_bytes()
                for p in self.repo.rglob("*") if ".git" not in p.relative_to(self.repo).parts and (p.is_symlink() or p.is_file())}

    def test_install_creates_no_scripts_and_is_idempotent(self):
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.repo / "scripts").exists())
        before = self.snapshot()
        self.assertEqual(self.integrate().returncode, 0)
        self.assertEqual(before, self.snapshot())
        self.assertIn("okf-runtime", (self.repo / "CLAUDE.md").read_text())

    STANDARDS = SOURCE / "skills/okf-setup/templates/CODING_STANDARDS.md"

    def test_install_writes_the_coding_standards_pointer_once(self):
        """A reviewer finds CODING_STANDARDS.md by name; the generated file sends it to
        the bundle's conventions and to `okf search --for-path`, and copies no rule."""
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CODING_STANDARDS.md", result.stdout)
        self.assertEqual((self.repo / "CODING_STANDARDS.md").read_bytes(), self.STANDARDS.read_bytes())
        before = self.snapshot()
        again = self.integrate()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("write ", again.stdout)
        self.assertEqual(before, self.snapshot())

    def test_coding_standards_pointer_costs_nothing_at_implementation_time(self):
        text = self.STANDARDS.read_text()
        for needle in ("knowledge/conventions/index.md", "knowledge/project/conventions.md",
                       "okf search --for-path", "/okf-write"):
            self.assertIn(needle, text)
        claude = (SOURCE / "skills/okf-setup/templates/CLAUDE-knowledge-section.md").read_text()
        self.assertNotIn("CODING_STANDARDS", claude)

    def test_customized_coding_standards_is_refused_and_nothing_changes(self):
        self.integrate()
        path = self.repo / "CODING_STANDARDS.md"
        path.write_text("# Our standards\nTabs, always.\n")
        (self.repo / "CLAUDE.md").write_text("# Identity\n")
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("CODING_STANDARDS.md", result.stderr)
        self.assertIn("merge explicitly", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_merged_coding_standards_holding_the_pointer_verbatim_is_kept(self):
        """The human merge for a project-owned file: paste the generated text into it.
        The helper then recognizes the file and leaves the project's rules alone."""
        path = self.repo / "CODING_STANDARDS.md"
        path.write_text("# Our standards\nTabs, always.\n\n" + self.STANDARDS.read_text())
        before = path.read_bytes()
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), before)
        self.assertNotIn("CODING_STANDARDS.md", result.stdout)

    def test_wiki_profile_gets_no_coding_standards(self):
        (self.repo / ".okf-profile").write_text("wiki\n")
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.repo / "CODING_STANDARDS.md").exists())

    def test_an_existing_knowledge_yaml_is_upgraded_in_place_not_duplicated(self):
        """A repository whose every workflow is `.yaml` renames the gate. Writing the
        template's own name regardless would install a SECOND gate workflow beside it,
        and the two would both run on every PR."""
        yml = self.repo / ".github/workflows/knowledge.yml"
        yaml = self.repo / ".github/workflows/knowledge.yaml"
        yaml.parent.mkdir(parents=True, exist_ok=True)
        yaml.write_bytes(self.historic("v0.8.2", "skills/okf-setup/templates/knowledge.yml"))
        yml.unlink(missing_ok=True)
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(yml.exists(), "a second gate workflow was installed")
        self.assertEqual(yaml.read_bytes(),
                         (SOURCE / "skills/okf-setup/templates/knowledge.yml").read_bytes())
        after = self.snapshot()
        self.assertEqual(self.integrate().returncode, 0)
        self.assertEqual(after, self.snapshot())

    def test_legacy_conversion_preserves_bundle_lock_and_custom_navigation(self):
        self.legacy()
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        after = self.snapshot()
        for name in ("knowledge/index.md", "scripts/mine.sh", ".okf-drift-version"):
            self.assertEqual(before[name], after[name])
        self.assertIn("knowledge/index.md", result.stderr)
        self.assertIn("First read docs/HANDOVER.md", (self.repo / "CLAUDE.md").read_text())
        for name in ("okf-check.sh", "okf-recall.sh", "okf-shim.sh"):
            self.assertFalse((self.repo / "scripts" / name).exists())
        self.assertEqual(self.integrate().returncode, 0)
        self.assertEqual(after, self.snapshot())

    def section(self, text, title):
        return re.search(rf"^## {re.escape(title)}\n.*?(?=^## |\Z)", text, re.M | re.S)[0].rstrip()

    def test_official_v0_8_2_sections_are_recognised_and_upgraded(self):
        self.assert_official_sections_upgrade("v0.8.2")

    def test_official_v0_9_1_sections_are_recognised_and_upgraded(self):
        self.assert_official_sections_upgrade("v0.9.1")

    def test_official_v0_9_2_sections_are_recognised_and_upgraded(self):
        self.assert_official_sections_upgrade("v0.9.2")

    def test_official_v0_21_0_sections_are_recognised_and_upgraded(self):
        self.assert_official_sections_upgrade("v0.21.0")

    def test_official_v0_22_0_sections_are_recognised_and_upgraded(self):
        self.assert_official_sections_upgrade("v0.22.0")

    def test_v0_13_0_consumer_upgrades_sections_and_workflow(self):
        """The outgoing release: a consumer carrying v0.13.0's official CLAUDE.md sections
        and gate workflow is upgraded in place, then a second run changes nothing."""
        tag = "v0.13.0"
        official = self.historic(tag, "skills/okf-setup/templates/CLAUDE-knowledge-section.md").decode()
        (self.repo / "CLAUDE.md").write_text("# Identity\n\n" + official + "\n## Other\nKeep this.\n")
        workflow = self.repo / ".github/workflows/knowledge.yml"
        workflow.parent.mkdir(parents=True)
        old_workflow = self.historic(tag, "skills/okf-setup/templates/knowledge.yml")
        workflow.write_bytes(old_workflow)
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("customized", result.stderr)
        text = (self.repo / "CLAUDE.md").read_text()
        current = (SOURCE / "skills/okf-setup/templates/CLAUDE-knowledge-section.md").read_text()
        for title in ("Knowledge Bundle", "Work Loop"):
            self.assertNotEqual(self.section(official, title), self.section(text, title), title)
            self.assertEqual(self.section(current, title), self.section(text, title), title)
        self.assertIn("Keep this.", text)
        self.assertNotEqual(workflow.read_bytes(), old_workflow)
        self.assertEqual(workflow.read_bytes(),
                         (SOURCE / "skills/okf-setup/templates/knowledge.yml").read_bytes())
        after = self.snapshot()
        again = self.integrate()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("write ", again.stdout)
        self.assertEqual(after, self.snapshot())

    def assert_official_sections_upgrade(self, tag):
        # The OUTGOING release's body digests must be in SECTIONS before the template text
        # moves; otherwise every consumer carrying the previous official body is refused
        # as "customized; merge explicitly" and cannot be upgraded at all.
        official = self.historic(tag, "skills/okf-setup/templates/CLAUDE-knowledge-section.md").decode()
        (self.repo / "CLAUDE.md").write_text("# Identity\n\n" + official + "\n## Other\nKeep this.\n")
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("customized", result.stderr)
        text = (self.repo / "CLAUDE.md").read_text()
        current = (SOURCE / "skills/okf-setup/templates/CLAUDE-knowledge-section.md").read_text()
        for title in ("Knowledge Bundle", "Work Loop"):
            self.assertIn(self.section(current, title), text, title)
        self.assertIn("Keep this.", text)
        after = self.snapshot()
        self.assertEqual(self.integrate().returncode, 0)
        self.assertEqual(after, self.snapshot())

    TEMPLATES = SOURCE / "skills/okf-setup/templates"
    TITLES = ("Knowledge Bundle", "Work Loop")

    def sha(self, data):
        return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()

    def official(self, tag=None):
        """The official CLAUDE.md sections and workflow at a release tag, or the current ones."""
        if tag is None:
            return ((self.TEMPLATES / "CLAUDE-knowledge-section.md").read_text(),
                    (self.TEMPLATES / "knowledge.yml").read_text())
        return (self.historic(tag, "skills/okf-setup/templates/CLAUDE-knowledge-section.md").decode(),
                self.historic(tag, "skills/okf-setup/templates/knowledge.yml").decode())

    def mark(self, text, yaml=False):
        record = f"okf-drift: project-owned sha256={self.sha(text)}"
        return f"# {record}" if yaml else f"<!-- {record} -->"

    def margins(self, base=None, marks=None):
        """The 2026-11-11 alvistar/margins shape: adapted Knowledge Bundle and Work Loop
        sections and a renamed, adapted `knowledge.yaml`, each marked project-owned with
        the official text it was adapted from (`base`, a tag, or the current templates);
        no CODING_STANDARDS.md. `marks` overrides a mark by title or "workflow"."""
        marks = marks or {}
        claude, workflow = self.official(base)
        lines = {"Knowledge Bundle": "Before editing, `okf search --for-path <file>` lists our rules too.",
                 "Work Loop": "5. **Review loops**: one review round, then ask."}
        for title in self.TITLES:
            mark = marks.get(title, self.mark(self.section(claude, title)))
            claude = claude.replace(f"## {title}\n", f"## {title}\n{mark}\n{lines[title]}\n", 1) if mark \
                else claude.replace(f"## {title}\n", f"## {title}\n{lines[title]}\n", 1)
        (self.repo / "CLAUDE.md").write_text("# Identity\n\n" + claude + "\n## Other\nKeep this.\n")
        yaml = self.repo / ".github/workflows/knowledge.yaml"
        yaml.parent.mkdir(parents=True)
        mark = marks.get("workflow", self.mark(workflow, yaml=True))
        yaml.write_text(workflow.replace("name: knowledge\n", f"name: knowledge\n{mark}\n# our runner\n", 1))
        return yaml

    def test_project_owned_items_are_skipped_and_the_run_continues(self):
        yaml = self.margins()
        kept_yaml = yaml.read_bytes()
        kept = {t: self.section((self.repo / "CLAUDE.md").read_text(), t) for t in self.TITLES}
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        for title in self.TITLES:
            self.assertIn(f"CLAUDE.md ## {title}: project-owned, skipped", result.stdout)
        self.assertIn(".github/workflows/knowledge.yaml: project-owned, skipped", result.stdout)
        # The official text each mark records is the current one: no notice.
        self.assertNotIn("moved on", result.stdout)
        text = (self.repo / "CLAUDE.md").read_text()
        for title in self.TITLES:
            self.assertEqual(self.section(text, title), kept[title])
        self.assertIn("Keep this.", text)
        self.assertEqual(yaml.read_bytes(), kept_yaml)
        self.assertFalse((self.repo / ".github/workflows/knowledge.yml").exists())
        # The run continued: the absent generated file was written.
        self.assertEqual((self.repo / "CODING_STANDARDS.md").read_bytes(), self.STANDARDS.read_bytes())
        after = self.snapshot()
        again = self.integrate()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("write ", again.stdout)
        self.assertEqual(after, self.snapshot())

    def test_a_marked_section_beside_an_official_one_lets_the_official_one_upgrade(self):
        claude, _ = self.official("v0.13.0")
        current, _ = self.official()
        claude = claude.replace(self.section(claude, "Knowledge Bundle"), self.section(current, "Knowledge Bundle"))
        mark = self.mark(self.section(current, "Knowledge Bundle"))
        claude = claude.replace("## Knowledge Bundle\n", f"## Knowledge Bundle\n{mark}\nOurs.\n", 1)
        (self.repo / "CLAUDE.md").write_text("# Identity\n\n" + claude)
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.repo / "CLAUDE.md").read_text()
        self.assertIn("Ours.", self.section(text, "Knowledge Bundle"))
        self.assertEqual(self.section(text, "Work Loop"), self.section(current, "Work Loop"))

    def test_project_owned_coding_standards_is_skipped(self):
        mark = self.mark(self.STANDARDS.read_bytes())
        path = self.repo / "CODING_STANDARDS.md"
        path.write_text(f"# Our standards\n{mark}\nTabs, always.\n")
        before = path.read_bytes()
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CODING_STANDARDS.md: project-owned, skipped", result.stdout)
        self.assertNotIn("moved on", result.stdout)
        self.assertEqual(path.read_bytes(), before)
        self.assertIn("okf-runtime", (self.repo / "CLAUDE.md").read_text())

    def test_a_mark_never_lets_an_unmarked_customized_item_through(self):
        self.margins(marks={"Knowledge Bundle": ""})
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("customized Knowledge Bundle section; merge explicitly", result.stderr)
        self.assertIn("project-owned", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_a_bare_mark_is_refused_and_names_the_closest_official_text(self):
        """A project adapted from an older official text must record THAT text, or the
        moved-on notice never fires. The refusal suggests the closest official text of the
        item, not the current one."""
        self.margins(base="v0.13.0", marks={"Work Loop": "<!-- okf-drift: project-owned -->"})
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("CLAUDE.md ## Work Loop", result.stderr)
        old, _ = self.official("v0.13.0")
        current, _ = self.official()
        self.assertIn(self.mark(self.section(old, "Work Loop")), result.stderr)
        self.assertNotIn(self.mark(self.section(current, "Work Loop")), result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_a_mark_recording_another_items_text_is_refused(self):
        """A Work Loop mark written on the line ABOVE `## Work Loop` falls inside the
        Knowledge Bundle section; it must not make that section project-owned."""
        current, workflow = self.official()
        wl = self.mark(self.section(current, "Work Loop"))
        claude = current.replace("## Work Loop\n", f"{wl}\n## Work Loop\nOurs.\n", 1)
        (self.repo / "CLAUDE.md").write_text("# Identity\n\n" + claude)
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("CLAUDE.md ## Knowledge Bundle", result.stderr)
        self.assertIn("not an official text of this item", result.stderr)
        self.assertEqual(before, self.snapshot())
        # An unknown record is refused the same way.
        self.margins(marks={"workflow": f"# okf-drift: project-owned sha256={'0' * 64}"})
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(".github/workflows/knowledge.yaml", result.stderr)
        self.assertIn("not an official text of this item", result.stderr)

    def test_a_kept_launcher_workflow_beside_legacy_scripts_lets_the_run_remove_them(self):
        """Every official workflow since v0.7.0 downloads the launcher from a URL ending in
        scripts/okf-shim.sh. That is no local run of the legacy script: the move to the
        launcher project-owned.md asks for must pass."""
        self.legacy()
        workflow = self.repo / ".github/workflows/knowledge.yml"
        _, official = self.official()
        self.assertIn("/scripts/okf-shim.sh", official)
        workflow.write_text(official.replace("\n", f"\n{self.mark(official, yaml=True)}\n", 1) + "# ours\n")
        kept = workflow.read_bytes()
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(".github/workflows/knowledge.yml: project-owned, skipped", result.stdout)
        self.assertEqual(workflow.read_bytes(), kept)
        for name in ("okf-check.sh", "okf-recall.sh", "okf-shim.sh"):
            self.assertFalse((self.repo / "scripts" / name).exists(), name)

    def test_a_kept_item_running_a_removed_script_is_refused(self):
        """A pre-v0.7 consumer: removing the legacy scripts while a project-owned workflow
        or section still runs them would break CI on every PR."""
        self.legacy()
        workflow = self.repo / ".github/workflows/knowledge.yml"
        official = workflow.read_text()
        workflow.write_text(official.replace("\n", f"\n{self.mark(official, yaml=True)}\n", 1) + "# ours\n")
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(".github/workflows/knowledge.yml", result.stderr)
        self.assertIn("scripts/okf-check.sh", result.stderr)
        self.assertEqual(before, self.snapshot())
        workflow.write_text(official)
        claude = (self.repo / "CLAUDE.md").read_text()
        section = self.section(claude, "Work Loop")
        (self.repo / "CLAUDE.md").write_text(claude.replace(
            "## Work Loop\n", f"## Work Loop\n{self.mark(section)}\nOurs.\n", 1))
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("CLAUDE.md ## Work Loop", result.stderr)
        self.assertIn("scripts/okf-", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_moved_official_text_is_announced_with_the_upstream_diff(self):
        yaml = self.margins(base="v0.13.0")
        before_yaml = yaml.read_bytes()
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        old, _ = self.official("v0.13.0")
        current, workflow = self.official()
        records = {f"CLAUDE.md ## {t}": self.mark(self.section(current, t)) for t in self.TITLES}
        records[".github/workflows/knowledge.yaml"] = self.mark(workflow, yaml=True)
        for item, record in records.items():
            self.assertIn(f"{item}: project-owned, skipped", result.stdout)
            self.assertIn(f"{item}: official text moved on", result.stdout)
            # The new record, ready for the mark once the user agreed to a merge.
            self.assertIn(record, result.stdout)
        # The upstream change is the diff between the two OFFICIAL texts, not the project's.
        old_kb = self.section(old, "Knowledge Bundle")
        removed = [l for l in old_kb.splitlines() if l not in current]
        added = [l for l in self.section(current, "Knowledge Bundle").splitlines() if l not in old]
        self.assertTrue(removed and added)
        self.assertIn("-" + removed[0], result.stdout.splitlines())
        self.assertIn("+" + added[0], result.stdout.splitlines())
        self.assertNotIn("+5. **Review loops**: one review round, then ask.", result.stdout)
        self.assertEqual(yaml.read_bytes(), before_yaml)

    YML = ".github/workflows/knowledge.yml"
    YAML = ".github/workflows/knowledge.yaml"

    def gate(self, name):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((self.TEMPLATES / "knowledge.yml").read_bytes())

    def test_a_yaml_gate_gets_a_section_that_names_it(self):
        """The section's fallback points an agent at the gate workflow: in a repository
        whose gate is `knowledge.yaml`, naming `knowledge.yml` points it at nothing."""
        self.gate(self.YAML)
        (self.repo / "CLAUDE.md").write_text("# Repo\n")
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.repo / "CLAUDE.md").read_text()
        current, _ = self.official()
        self.assertEqual(self.section(text, "Knowledge Bundle"),
                         self.section(current, "Knowledge Bundle").replace(self.YML, self.YAML))
        self.assertIn(self.YAML, text)
        self.assertNotIn(self.YML, text)
        after = self.snapshot()
        again = self.integrate()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("write ", again.stdout)
        self.assertEqual(after, self.snapshot())

    def test_a_yaml_section_naming_the_yaml_gate_upgrades_with_no_refusal(self):
        """An official text whose gate name the owner corrected to `knowledge.yaml` is
        still that official text: it upgrades, and is not refused as customized. A section
        an earlier run wrote with the template's `knowledge.yml` is corrected the same way."""
        current, _ = self.official()
        for tag, rename in (("v0.13.0", True), (None, True), ("v0.13.0", False), (None, False)):
            with self.subTest(tag=tag, rename=rename):
                self.setUp()
                self.gate(self.YAML)
                claude, _ = self.official(tag)
                if rename:
                    claude = claude.replace(self.YML, self.YAML)
                (self.repo / "CLAUDE.md").write_text("# Identity\n\n" + claude + "\n## Other\nKeep this.\n")
                result = self.integrate()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("customized", result.stderr)
                text = (self.repo / "CLAUDE.md").read_text()
                for title in self.TITLES:
                    self.assertEqual(self.section(text, title),
                                     self.section(current, title).replace(self.YML, self.YAML), title)
                self.assertNotIn(self.YML, text)
                self.assertIn("Keep this.", text)
                self.assertFalse((self.repo / self.YML).exists())

    def test_a_yml_gate_keeps_the_template_name(self):
        """A `.yml` repository behaves as before: the section names `knowledge.yml`, and a
        section naming a `knowledge.yaml` the repository does not have is customized."""
        self.gate(self.YML)
        (self.repo / "CLAUDE.md").write_text("# Repo\n")
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.repo / "CLAUDE.md").read_text()
        current, _ = self.official()
        self.assertEqual(self.section(text, "Knowledge Bundle"), self.section(current, "Knowledge Bundle"))
        self.assertNotIn(self.YAML, text)
        (self.repo / "CLAUDE.md").write_text(text.replace(self.YML, self.YAML))
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("customized Knowledge Bundle section", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_a_marked_yaml_section_recording_the_current_text_is_not_moved_on(self):
        """A mark records the official text with the template's gate name, so the digests
        and the archive stay as they are; the `.yaml` name in the kept section is no
        upstream change."""
        yaml = self.margins()
        claude = (self.repo / "CLAUDE.md").read_text().replace(self.YML, self.YAML)
        (self.repo / "CLAUDE.md").write_text(claude)
        self.assertIn(self.YAML, self.section(claude, "Knowledge Bundle"))
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CLAUDE.md ## Knowledge Bundle: project-owned, skipped", result.stdout)
        self.assertNotIn("moved on", result.stdout)
        text = (self.repo / "CLAUDE.md").read_text()
        for title in self.TITLES:
            self.assertEqual(self.section(text, title), self.section(claude, title))
        self.assertTrue(yaml.exists())
        # A mark recording an older text announces only the official change between them.
        self.setUp()
        self.margins(base="v0.13.0")
        (self.repo / "CLAUDE.md").write_text((self.repo / "CLAUDE.md").read_text().replace(self.YML, self.YAML))
        result = self.integrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CLAUDE.md ## Knowledge Bundle: official text moved on", result.stdout)
        self.assertFalse(any(self.YAML in l for l in result.stdout.splitlines() if l[:1] in "+-"))

    def test_a_bare_marked_yaml_section_is_offered_the_template_named_record(self):
        """The bare-mark suggestion records the official text as archived, with the
        template's gate name, whatever name the kept section uses."""
        self.margins(base="v0.13.0", marks={"Knowledge Bundle": "<!-- okf-drift: project-owned -->"})
        (self.repo / "CLAUDE.md").write_text((self.repo / "CLAUDE.md").read_text().replace(self.YML, self.YAML))
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        old, _ = self.official("v0.13.0")
        self.assertIn(self.mark(self.section(old, "Knowledge Bundle")), result.stderr)

    def test_no_official_text_names_the_yaml_gate(self):
        """The `.yaml` gate name maps back to the template's without ambiguity only while
        no official text already names `knowledge.yaml`."""
        for path in sorted((self.TEMPLATES / "official").iterdir()):
            with self.subTest(digest=path.name):
                self.assertNotIn(self.YAML, path.read_text())

    def test_every_official_text_is_archived_under_its_digest(self):
        """A notice shows the upstream change only when the text the mark records is
        still at hand. The archive holds every recognized official text and the current
        ones; a template change fails here until its new text is archived. The reverse
        holds too: an archived text whose digest is missing from SECTIONS/WORKFLOWS means a
        consumer on that official text is refused as customized."""
        spec = importlib.util.spec_from_file_location("okf_integrate", SOURCE / "scripts/okf-integrate.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        current, workflow = self.official()
        wanted = {*module.WORKFLOWS, *module.STANDARDS_FILES, *(d for s in module.SECTIONS.values() for d in s),
                  self.sha(workflow), self.sha(self.STANDARDS.read_bytes()),
                  *(self.sha(self.section(current, t)) for t in module.SECTIONS)}
        archive = self.TEMPLATES / "official"
        for name in sorted(wanted):
            with self.subTest(digest=name):
                self.assertEqual(self.sha((archive / name).read_bytes()), name)
        self.assertEqual(sorted(p.name for p in archive.iterdir()), sorted(wanted))

    def test_frontmatter_okf_accepts_is_not_parsed_as_strict_yaml(self):
        # okf accepts a description whose value starts with an unquoted backtick; a strict
        # YAML parser raises on it, and 12 concepts on the reference consumer carry one.
        # Only code_refs is needed here, so it is read with the bootstrap's line rule.
        self.legacy()
        concept = self.repo / "knowledge/concept.md"
        head = '---\ntype: Reference\ndescription: `a/b.sh` runs on every push\n'
        concept.write_text(head + "code_refs:\n  - src/app.py\n  - 'docs/notes.md'\n---\nBody.\n")
        before = self.snapshot()
        result = self.integrate("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())
        # The same description, with a binding to a deletion candidate: the list is still read.
        concept.write_text(head + "code_refs:\n  - scripts/okf-check.sh\n---\nBody.\n")
        before = self.snapshot()
        result = self.integrate("--dry-run")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("code_refs binds a deletion candidate", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_modified_wrapper_preflight_changes_nothing_even_with_upgrade(self):
        self.legacy()
        with (self.repo / "scripts/okf-check.sh").open("a") as f:
            f.write("# custom\n")
        before = self.snapshot()
        result = self.integrate("--tag", "v0.8.0")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("scripts/okf-check.sh", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_preflight_rejects_each_customized_candidate(self):
        self.legacy()
        for name in ("scripts/okf-shim.sh", "scripts/okf-recall.sh", ".github/workflows/knowledge.yml", "CLAUDE.md"):
            path = self.repo / name
            original = path.read_bytes()
            if name == "CLAUDE.md":
                path.write_bytes(original.replace(b"## Work Loop", b"## Work Loop\nCustom rule."))
            else:
                path.write_bytes(original + b"# custom\n")
            before = self.snapshot()
            result = self.integrate()
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn(name, result.stderr)
            self.assertEqual(before, self.snapshot())
            path.write_bytes(original)

    def test_preflight_rejects_symlinks_including_parent_directories(self):
        self.legacy()
        for name in ("scripts/okf-check.sh", "scripts/okf-shim.sh", "CLAUDE.md", ".okf-drift-version"):
            path = self.repo / name
            original = path.read_bytes()
            external = self.base / "external"
            external.write_bytes(original)
            path.unlink()
            path.symlink_to(external)
            before = self.snapshot()
            result = self.integrate()
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("symlink", result.stderr)
            self.assertEqual(before, self.snapshot())
            self.assertEqual(external.read_bytes(), original)
            path.unlink()
            path.write_bytes(original)
        scripts = self.repo / "scripts"
        moved = self.base / "outside-scripts"
        scripts.rename(moved)
        scripts.symlink_to(moved, target_is_directory=True)
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("symlink", result.stderr)

    def test_code_refs_and_bindings_refuse_deletion(self):
        self.legacy()
        concept = self.repo / "knowledge/concept.md"
        for target in ("scripts/okf-check.sh", "./scripts/okf-recall.sh#main", "scripts", "scripts/*", "."):
            concept.write_text(f'---\ntype: Reference\ncode_refs: ["{target}"]\n---\n')
            before = self.snapshot()
            result = self.integrate()
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("code_refs", result.stderr)
            self.assertEqual(before, self.snapshot())
        concept.unlink()

    def test_code_ref_alias_to_deletion_candidate_is_protected(self):
        self.legacy()
        (self.repo / "gate-alias").symlink_to("scripts/okf-check.sh")
        (self.repo / "knowledge/concept.md").write_text('---\ntype: Reference\ncode_refs: [gate-alias]\n---\n')
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("code_refs", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_old_pin_requires_explicit_upgrade_and_failed_download_is_nondestructive(self):
        self.legacy()
        self.pin("v0.22.0")
        before = self.snapshot()
        result = self.integrate()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("v0.23.0", result.stderr)
        self.assertEqual(before, self.snapshot())
        sums = self.release / "SHA256SUMS"
        original = sums.read_bytes()
        sums.unlink()
        self.assertEqual(self.integrate("--tag", "v0.23.0").returncode, 2)
        self.assertEqual(before, self.snapshot())
        sums.write_bytes(original)
        result = self.integrate("--tag", "v0.23.0", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())
        result = self.integrate("--tag", "v0.23.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.repo / ".okf-drift-version").read_text().startswith("v0.23.0\n"))


if __name__ == "__main__":
    unittest.main()
