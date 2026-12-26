#!/usr/bin/env python3
"""Install/convert only OKF integration. Python 3.11+, no third-party imports; plugin-local, never copied.

No scaffold or bundle writes. Preflight all candidates before staging a pin or
changing anything. Unknown integrations require a human merge, not a guessed migration.
"""
import argparse
import difflib
import fnmatch
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

PLUGIN = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN / "skills/okf-setup/templates"
# The current templates install okf v0.9.2 and describe a gate that asks for no log: an
# older gate reads that okf's warnings as failures, so the pin moves with the templates.
MINIMUM = (0, 23, 0)
# Measured from official source tags, NOT from the consumer's possibly upgraded pin.
# v0.5.0/v0.5.1, then v0.6.0/v0.6.1/v0.6.2 respectively.
SHIMS = {
    "8d97f7a7a70341f346a32cde9b319258fb81baa95c5c666c70501b1509c1c185",
    "6767117dcfb9e1bc5096f102af3edac1f5ac246bdbc9097084dad1d4a43ece79",
}
WORKFLOWS = {
    "84c2669a3da9249431771f8a861074161ce7edca73430c534eee546c87d16260",  # v0.5.0-v0.5.1
    "c9cfd3865f4886360e6c3b0259c4a6906f9d616606fcc16016a0e63c9da333a3",  # v0.6.0-v0.6.2
    "bb19190ef4d0f91ad149f33a1c75aa56f3595312b9bd060512c3e42f663195f0",  # v0.7.0-v0.12.0 (okf v0.3.0)
    "a6ce4bd268e5cd2eb32a31aed2a13459815e573c20d6160614e55ced5cdf949c",  # v0.13.0 (okf v0.6.0)
    "ff135fbc1ec08608a2ac1bf453ef4e96a69575c0a82457419dcb081e84394bc3",  # v0.14.0, the last with drift
    "7dee19d1bf2d2865c7b0cfacfd96f81b8be5bbe7d569e427d817c2bfa52e6641",  # v0.15.0-v0.19.2 (okf v0.6.0)
    "a3eb93cad767c30add80565a197341e4d80fc378054ab8efc6c9e2dd993d4c5f",  # v0.20.0 (okf v0.9.0)
    "110ed534a21ad05b01a6d5885c61254fbb0f91feb75310d9abb072c6cea6fc48",  # v0.21.0-v0.22.0 (okf v0.9.0)
}
# Accepted official template digests; the current template text is compared separately.
# Each entry names the releases whose template body digests to it, measured from the
# source tags. The OUTGOING release's digests must be here BEFORE the template changes,
# or every consumer still carrying the previous official body is refused as customized.
SECTIONS = {
    "Knowledge Bundle": {
        "0c641e5e55c92165a85e76920416b1676906c7c24db4cf33c4a5d044f3d6b485",  # v0.4.0-v0.6.2
        "372e7ee23c7fe542a3808c6724fd590df150a9d4c77037739a8da4303edefe8d",  # v0.7.0-v0.8.2
        "16fa3ecb217b7c0ef288c9f3f143ea4dd3addf15541e119756122fda7823ffc5",  # v0.9.0-v0.11.0
        "bb2ec783b4be0f157651e18d7b9e850e865d53060c37caa54eedc6b5204da104",  # v0.12.0-v0.13.0
        "d730317603070736efb58a738281fe9cba3bab28548e90f32c7e51dae113118f",  # v0.14.0
        "c3ee51d02e0cd6c4c81885e082d0074a49a37e39df48ba5d28b379df6083d068",  # v0.15.0-v0.20.0
        "5175b4cd97ea593a178a750496c5fea236eaec007c654c6e3fd2342d2029f90d",  # v0.21.0
        "38a64e825835922d9dfb795206e0a39a25e92f49fdc10b6750c073eaf023ec86",  # v0.22.0
    },
    "Work Loop": {
        "c8ad36698d80128dae3b77e4f34b82d0c50ebddb50f54313cccf6fcb125ba214",  # v0.4.0-v0.6.2
        "0b46146628754f0316d682ae29210bd17a928076c174eef433236f41eee4849c",  # v0.7.0
        "dfacead5b7d2f4ad91889329fb157a59a13bf3edc1aedd2d5c492b027279f09f",  # v0.8.0-v0.8.2
        "e9a9556dff30fe8af69b550524116927e9a3e6424405ce6e89107e6c78300171",  # v0.9.0-v0.9.1
        "460a6d6b3a957bdd92917b1d350fe5ac5921ef36393af99e3adae9044e01d3e3",  # v0.9.2
        "00ddca47f3cf18f6aeafa01529d2cfaf4c52320770f92ade354bebf0fedf688f",  # v0.10.0-v0.11.0
        "cd754f2955590c540f67fef9692ace3d52e43d50cbe938a56058bc1cb8208506",  # v0.12.0-v0.13.0
        "0e3c29e38020e39200b187dc6c25c15cb5f60fc5396bf4c9be181b8f2ee28c4e",  # v0.14.0
        "29b47b64f0d64d43e43d777aee9d0671d74e3cd3a42dc8cb6fa6ab30955627aa",  # v0.15.0-v0.21.0
        "65ed5f32f833b833d9151ab0142caee171de1075e21b3d4797ec117352dc1f32",  # v0.22.0
    },
}
# Whole-file digests of earlier official CODING_STANDARDS.md templates, replaced in place.
# As with SECTIONS: add the OUTGOING release's digest BEFORE the template text changes.
STANDARDS_FILES = set()
LEGACY = [f"scripts/{name}.sh" for name in ("okf-check", "okf-recall", "okf-shim")]
# Every official text above and the current ones, each in a file named by its digest, so a
# project-owned item's notice can show the upstream change. A template change is archived
# in the same commit (okf-launcher-selftest.py fails until it is).
ARCHIVE = TEMPLATES / "official"
# The owner's declaration that a managed item is the project's: an HTML comment in
# Markdown, a comment in YAML, recording the official text the project adapted.
# The gate workflow every official CLAUDE.md text names; a consumer's may be `.yaml`.
TEMPLATE_GATE = ".github/workflows/knowledge.yml"
MARK = re.compile(r"(?:<!--|#)[ \t]*okf-drift:[ \t]*project-owned\b(?:[ \t]+sha256=([0-9a-f]{64})\b)?")


def mark_text(item, official):
    record = f"okf-drift: project-owned sha256={digest(official)}"
    return f"# {record}" if item.endswith((".yml", ".yaml")) else f"<!-- {record} -->"


def lines(data):
    return [line + "\n" for line in data.decode().splitlines()]


def owned(item, text, official, known, kept):
    """True when the project marked the item as its own: record the kept text in `kept`,
    print the skip and, when the official text moved on since the recorded one, the
    upstream diff. `known` holds the digests of the item's earlier official texts."""
    match = MARK.search(text)
    if not match:
        return False
    current = digest(official)
    known = {*known, current}
    if not match[1]:
        # Suggest the official text the project most likely adapted, not the current one:
        # a wrong baseline would hide every upstream change made since.
        bare = MARK.sub("", text).encode()
        closest = max(sorted(known), key=lambda name: difflib.SequenceMatcher(
            None, (ARCHIVE / name).read_bytes() if name != current else official, bare).ratio())
        base = (ARCHIVE / closest).read_bytes() if closest != current else official
        raise ValueError(f"{item}: project-owned mark records no official text; the closest is "
                         f"`{mark_text(item, base)}`, confirm it is the text the project adapted")
    if match[1] not in known:
        raise ValueError(f"{item}: project-owned mark records sha256={match[1]}, "
                         "not an official text of this item; record the one the project adapted")
    kept[item] = text
    print(f"{item}: project-owned, skipped")
    if match[1] != current:
        print(f"{item}: official text moved on since the project adapted it; upstream diff follows; "
              f"after a merge the user agreed to, record `{mark_text(item, official)}`")
        sys.stdout.writelines(difflib.unified_diff(lines((ARCHIVE / match[1]).read_bytes()), lines(official),
                                                   f"official sha256={match[1]}", f"official sha256={current}"))
    return True


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular(root, relative):
    path = root / relative
    for part in [path, *path.parents]:
        if part == root:
            break
        if part.is_symlink():
            raise ValueError(f"{part}: symlink; no changes made")
    if path.exists() and not path.is_file():
        raise ValueError(f"{path}: not a regular file")
    return path.read_bytes() if path.exists() else None


def sections(text):
    found = {}
    for match in re.finditer(r"^## ([^\n]+)\n.*?(?=^## |\Z)", text, re.M | re.S):
        title = match[1]
        if title in found and title in (*SECTIONS, "Navigation"):
            raise ValueError(f"CLAUDE.md: duplicate {title} section")
        found[title] = match
    return found


def instructions(old, kept, gate=TEMPLATE_GATE):
    """The sections name the consumer's gate workflow. Every official text names the
    template's, so an existing section is compared after mapping `gate` back to it: the
    digests, the archive and a mark's record stay those of the official text."""
    def official(text):
        return text.replace(gate, TEMPLATE_GATE)

    template = (TEMPLATES / "CLAUDE-knowledge-section.md").read_text()
    target = sections(template)
    text = old.decode() if old is not None else ""
    existing = sections(text)
    # Navigation is project-owned: preserve any existing read order byte-for-byte.
    owns = set()
    for title in SECTIONS:
        if title in existing:
            body = official(existing[title][0].rstrip())
            if owned(f"CLAUDE.md ## {title}", body, target[title][0].rstrip().encode(), SECTIONS[title], kept):
                owns.add(title)
            elif body != target[title][0].rstrip() and digest(body.encode()) not in SECTIONS[title]:
                raise ValueError(f"CLAUDE.md: customized {title} section; merge explicitly, "
                                 "or the owner marks it project-owned (README, Project-owned items)")
    for title in (*SECTIONS, "Navigation"):
        existing = sections(text)
        new = target[title][0].rstrip().replace(TEMPLATE_GATE, gate)
        if title in existing:
            if title == "Navigation" or title in owns:
                continue
            match = existing[title]
            end = match.start() + len(match[0].rstrip())
            text = text[:match.start()] + new + text[end:]
        else:
            text += ("\n\n" if text and not text.endswith("\n\n") else "") + new + "\n\n"
    return text.encode()


def validate_pin(data):
    lines = data.decode().splitlines()
    if not lines or not re.fullmatch(r"v\d+\.\d+\.\d+", lines[0]):
        raise ValueError(".okf-drift-version: invalid tag; use --tag with an explicit release")
    if tuple(map(int, lines[0][1:].split("."))) < MINIMUM:
        raise ValueError(".okf-drift-version: requires v0.23.0 or newer; use --tag v0.23.0 or a later release")
    hashes = {}
    for line in lines[1:]:
        match = re.fullmatch(r"([0-9a-f]{64})  (okf-[a-z0-9-]+\.(?:sh|py))", line)
        if not match or match[2] in hashes:
            raise ValueError(".okf-drift-version: malformed or duplicate digest")
        hashes[match[2]] = match[1]
    for name in ("okf-shim.sh", "okf-check.sh", "okf-recall.sh"):
        if name not in hashes:
            raise ValueError(f".okf-drift-version: missing digest for {name}")


def protects(target, removed, root):
    if not isinstance(target, str):
        raise ValueError("non-string code_ref")
    path = target.split("#", 1)[0]
    # Includes directory code_refs, glob targets, dotted paths and absolute paths.
    # Resolve aliases too: deleting the real script would break a code_ref to its symlink.
    normalized = os.path.relpath((root / path).resolve(), root)
    return any(normalized == "." or name == normalized or name.startswith(normalized + "/")
               or fnmatch.fnmatchcase(name, normalized) for name in removed)


def code_refs(front):
    """Read code_refs from frontmatter text with the bundle's own line rule.

    The gate parses frontmatter line by line, and okf accepts values a
    strict YAML parser rejects -- a description whose value starts with an unquoted
    backtick, for one, which 12 concepts on the reference consumer carry. Only code_refs
    is needed here, so read it the same way rather than parsing the whole mapping.
    """
    def unquote(value):
        return re.sub(r"""^(["'])(.*)\1$""", r"\2", value)

    refs, inside = [], False
    for line in front.split("\n"):
        opener = re.fullmatch(r"code_refs:\s*(.*?)\s*", line)
        if opener:
            # An inline sequence closes the block immediately; "code_refs: []" is empty.
            inside = not opener[1]
            if opener[1].startswith("[") and opener[1].endswith("]"):
                refs.extend(item for item in
                            (unquote(x.strip()) for x in opener[1][1:-1].split(",")) if item)
            continue
        if re.match(r"[A-Za-z_]+:", line):
            inside = False
            continue
        item = re.fullmatch(r"\s*-\s+(.+?)\s*", line) if inside else None
        if item:
            refs.append(unquote(item[1]))
    return refs


def check_code_refs(root, removed):
    bundle = root / "knowledge"
    if bundle.is_symlink():
        raise ValueError(f"{bundle}: symlink; cannot verify deletion safety")
    for file in sorted(bundle.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"{file}: symlink; cannot verify deletion safety")
        if not file.is_file() or file.suffix != ".md":
            continue
        text = file.read_text()
        if text.startswith("---\n"):
            parts = text.split("\n---", 2)
            if len(parts) < 2:
                raise ValueError(f"{file}: malformed frontmatter")
            if any(protects(ref, removed, root) for ref in code_refs(parts[0][4:])):
                raise ValueError(f"{file}: code_refs binds a deletion candidate; migration refused")
        if any(name in text for name in LEGACY):
            print(f"okf-integrate: historical operational reference in {file}; left untouched, CLAUDE.md is authoritative", file=sys.stderr)


def workflow_name(root):
    """The consumer's gate workflow. The template ships `.yml`, but a repository whose
    every other workflow is `.yaml` renames it; writing the template name regardless
    would install a SECOND gate beside the one already there."""
    renamed = ".github/workflows/knowledge.yaml"
    if (root / renamed).is_file() and not (root / TEMPLATE_GATE).is_file():
        return renamed
    return TEMPLATE_GATE


def wiki(root):
    """A bundle declared `wiki` in `.okf-profile` describes no code: no review pointer."""
    profile = regular(root, ".okf-profile")
    return profile is not None and profile.decode().strip() == "wiki"


def standards(old, kept):
    """CODING_STANDARDS.md is a pointer a code reviewer finds by name; no CLAUDE.md line
    names it, so it costs nothing at implementation time. A project-owned file is a human
    merge: it is accepted once it holds the generated text verbatim."""
    template = (TEMPLATES / "CODING_STANDARDS.md").read_bytes()
    if old is not None and owned("CODING_STANDARDS.md", old.decode(), template, STANDARDS_FILES, kept):
        return old
    if old is None or digest(old) in STANDARDS_FILES:
        return template
    if template.strip() in old:
        return old
    raise ValueError("CODING_STANDARDS.md: customized or project-owned; merge explicitly, "
                     "or the owner marks it project-owned (README, Project-owned items)")


def integrate(root, tag, dry_run):
    gate = workflow_name(root)
    candidates = [*LEGACY, "CLAUDE.md", gate, ".okf-drift-version"]
    if not wiki(root):
        candidates.append("CODING_STANDARDS.md")
    before = {name: regular(root, name) for name in candidates}
    removed = []
    for name in LEGACY:
        data = before[name]
        if data is None:
            continue
        basename = Path(name).name
        if basename == "okf-shim.sh":
            recognized = digest(data) in SHIMS
        else:
            command = f'exec "$(dirname "$0")/okf-shim.sh" {basename} "$@"\n'
            comment = f"# {basename} from alvistar/okf-drift at the tag in .okf-drift-version — see scripts/okf-shim.sh.\n"
            recognized = data in [("#!/bin/sh\n" + command).encode(), ("#!/bin/sh\n" + comment + command).encode()]
        if not recognized:
            raise ValueError(f"{root / name}: unrecognized or customized legacy file")
        removed.append(name)
    kept = {}
    changes = {"CLAUDE.md": instructions(before["CLAUDE.md"], kept, gate)}
    workflow = (TEMPLATES / "knowledge.yml").read_bytes()
    old_workflow = before[gate]
    if old_workflow is not None and owned(gate, old_workflow.decode(), workflow, WORKFLOWS, kept):
        workflow = old_workflow
    elif old_workflow is not None and old_workflow != workflow and digest(old_workflow) not in WORKFLOWS:
        raise ValueError(f"{root / gate}: customized workflow; merge explicitly, "
                         "or the owner marks it project-owned (README, Project-owned items)")
    changes[gate] = workflow
    if "CODING_STANDARDS.md" in before:
        changes["CODING_STANDARDS.md"] = standards(before["CODING_STANDARDS.md"], kept)
    # A project-owned item is kept as it is: it must not run a script this run deletes.
    # A URL is no local run: every official workflow since v0.7.0 downloads the launcher
    # from .../scripts/okf-shim.sh.
    for item, text in kept.items():
        local = re.sub(r"[A-Za-z][A-Za-z0-9+.-]*://\S+", "", text)
        for name in removed:
            if name in local:
                raise ValueError(f"{item}: project-owned and still runs {name}, which this run removes; "
                                 "the owner updates the item first")
    check_code_refs(root, removed)
    # Pin generation is staged only AFTER every consumer candidate passed preflight.
    if tag:
        with tempfile.TemporaryDirectory(prefix="okf-pin-stage-") as stage:
            subprocess.run(["sh", str(PLUGIN / "scripts/okf-pin.sh"), tag, stage], check=True)
            changes[".okf-drift-version"] = (Path(stage) / ".okf-drift-version").read_bytes()
    pin = changes.get(".okf-drift-version", before[".okf-drift-version"])
    if pin is None:
        raise ValueError("missing .okf-drift-version; choose a released --tag v0.23.0 or newer")
    validate_pin(pin)
    changes = {name: data for name, data in changes.items() if data != before[name]}
    for name in changes:
        print(f"write {root / name}")
    for name in removed:
        print(f"remove {root / name}")
    if dry_run:
        return
    # Recheck candidates immediately before applying, catching edits during a download.
    for name, data in before.items():
        if regular(root, name) != data:
            raise ValueError(f"{root / name}: changed during preflight; retry")
    for name, data in changes.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".okf-integrate-", delete=False) as file:
            staged = Path(file.name)
            try:
                file.write(data)
                file.flush()
                os.chmod(staged, path.stat().st_mode & 0o777 if path.exists() else 0o644)
                os.replace(staged, path)
            finally:
                staged.unlink(missing_ok=True)
    for name in removed:
        (root / name).unlink()
    print("okf-integrate: integration current; knowledge/ untouched")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--tag", help="explicit pin upgrade, using release SHA256SUMS; minimum v0.23.0")
    parser.add_argument("--dry-run", action="store_true", help="preflight and show changes without writing")
    args = parser.parse_args()
    try:
        root = args.repo_root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"{root}: not a directory")
        integrate(root, args.tag, args.dry_run)
    except (ValueError, OSError, UnicodeError, subprocess.CalledProcessError) as error:
        print(f"okf-integrate: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
