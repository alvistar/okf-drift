---
name: okf-migrate
disable-model-invocation: true
description: |
  Bring an existing OKF bundle and its integration up to date, in six independent parts.
  Drop
  drift: delete `drift.lock`, take the drift steps out of the CI workflow and the
  CLAUDE.md knowledge section, and on request review every concept against the writing
  rule. Install `CODING_STANDARDS.md`, the pointer a code reviewer
  follows to the bundle's conventions. Upgrade the pin to the installed plugin's release,
  with every generated file it brings. Then rewrite links to repository files outside the
  bundle into the form okf v0.9.0 reads, and move the bundle to OKF v0.3 (`okf_version`,
  bundle title and description, `sources` relative to the concept, `superseded_by`, the
  hyphen in index rows). Last,
  drop the state files: owed work goes to issues, measurements to decisions, then
  `project/state.md` and `project/state-evidence.md` go. Works on both profiles (code and wiki). Safe to run twice; nothing commits.

  MANUAL TRIGGER ONLY: invoke only when the user types /okf-migrate.

  Trigger on: "/okf-migrate", "drop state.md", "remove the state files", "the gate says
  run /okf-migrate", "the gate says drift.lock found",
  "drop drift", "upgrade okf-drift", "the runtime says the user can run /okf-migrate",
  "the gate says link destination in angle brackets", "upgrade okf to v0.9.2".
---

# /okf-migrate — bring an older bundle up to date

Six parts, each idempotent, each run only when its sign is present:

| Sign | Part |
|---|---|
| a `drift.lock` at the repository root; the gate says `drift.lock found` | **Part 1 — Drop drift** |
| code profile, and no `CODING_STANDARDS.md` at the repository root, or one with neither the generated text of `$PLUGIN_ROOT/skills/okf-setup/templates/CODING_STANDARDS.md` nor an `okf-drift: project-owned` mark | **Part 2 — Coding standards pointer** |
| the tag on line 1 of `.okf-drift-version` is older than `$PLUGIN_ROOT/VERSION`; the runtime says `okf-drift X.Y.Z is installed; this repository pins vA.B.C` | **Part 3 — Upgrade the pin** |
| the installed plugin's gate (Part 4 says how to run it) prints `link destination in angle brackets` or `link syntax inside a code span` | **Part 4 — Links outside the bundle** |
| the root `index.md` declares an `okf_version` older than `"0.3"`, or none; the gate says `okf_version is older than "0.3"`; or an `index.md` row has a long dash after its link (`git grep -nE '^[-*] \[[^]]+\]\([^)]+\) —' -- 'knowledge/*index.md'`; an example in a fence does not count) | **Part 5 — Format OKF v0.3** |
| a `project/state-evidence.md`, or a `project/state.md` that lists what works or passes 100 lines | **Part 6 — Drop the state files** |

Check every sign first and say which parts apply. Run them in order. Part 1 runs the
integration helper, which also does Part 2's work; after Part 1, Part 2 is only its check.
Part 3 runs against the pin the earlier parts left; Parts 4, 5 and 6 run after it, on the pin
Part 3 moved, because a gate pinned to an older release refuses what they write.

Set `PLUGIN_ROOT` to two directories above this skill's absolute base directory supplied
by the host. **Every command runs from the target repository root.** Nothing here
commits, pushes or opens a PR. `REPO_ROOT` is the target repository's absolute root
(`git rev-parse --show-toplevel`).

Parts 1, 2 and 3 run the integration helper and may ask the user about the files it
manages. `$PLUGIN_ROOT/skills/okf-setup/references/project-owned.md` is the one text for
how you speak about them: its **Explain the run** says when and how to explain the run,
covering every part that applies, and its **Ask about an item** says how to ask about one
file and lists the options, in the user's language and its plain words.

The bundle is `knowledge/` unless the repository keeps it elsewhere (the CLAUDE.md
knowledge section names it). It must hold a root `index.md`. If it does not, stop: the
bundle is incomplete, and `/okf-setup` is the job, not this one.

A root `log.md` and a `log/` folder are an archive since 0.23.0: leave both as they are,
frozen or not. No part writes a log line; what each part changed goes in the commit message.

# Part 1 — Drop drift

okf-drift v0.15.0 removed the drift tool: no `drift.lock`, no bindings, no re-stamp, no
drift step in the gate. The code is the source of truth; the bundle holds what the code
does not say, and a concept found wrong while relied on is fixed as an ordinary edit
(read-repair). See `docs/adr/0002-drop-drift-code-is-the-source-of-truth.md` in the
plugin. A gate pinned to v0.15.0 or newer fails while `drift.lock` exists, and names this
skill.

There is no script for this part: you make each change, and you show the user every
change to `CLAUDE.md` and to the workflow before writing it. `okf validate --drift` is
okf's own check for dead `code_refs` paths, not the removed tool: leave it wherever it
appears.

## Step 1.1 — Delete the lock

```bash
git rm drift.lock
```

When it is untracked, `rm drift.lock`. Already gone: nothing to do. Delete nothing else
in the bundle: `code_refs` stay, as the place each concept says to look.

## Step 1.2 — Update the integration and the pin

Three files carry the old integration: the `## Knowledge Bundle` and `## Work Loop`
sections of `CLAUDE.md`, the CI workflow `.github/workflows/knowledge.yml` (or
`knowledge.yaml`), and the pin `.okf-drift-version`. The plugin's integration helper
rewrites all three when the sections and the workflow match a known official version.
Preview it first:

```bash
python3 "$PLUGIN_ROOT/scripts/okf-integrate.py" --repo-root "$REPO_ROOT" --tag v0.23.0 --dry-run
```

`REPO_ROOT` is the absolute target repository root. Use the newest released tag at or
above v0.23.0 in place of `v0.23.0`. The preview prints a `write …` line per file it
would change and writes nothing. When it exits 0, show the user, before anything is written, what each named file becomes: for
`CLAUDE.md`, a diff of its `Knowledge Bundle` and `Work Loop` sections against the
template's
(`$PLUGIN_ROOT/skills/okf-setup/templates/CLAUDE-knowledge-section.md`); for the workflow,
`diff -u` against `$PLUGIN_ROOT/skills/okf-setup/templates/knowledge.yml`; for the pin,
the new tag; for `CODING_STANDARDS.md`, its new content (Part 2 says what it is). Wait for an OK, then run the same command without `--dry-run`.

**Project-owned items.** An item the owner marked `okf-drift: project-owned` is
skipped (`<item>: project-owned, skipped`) while the rest installs. When the output holds
a `project-owned` line, read `$PLUGIN_ROOT/skills/okf-setup/references/project-owned.md`
and act on every `official text moved on` notice as it says, before the hand-back: the
upstream change reaches the item only through a merge the user agreed to.

When it refuses with `customized … section; merge explicitly` or `customized workflow;
merge explicitly`, it wrote nothing, the pin included. The repository changed an official
text without the mark. Ask the user about each such item as **Ask about an item** in
`project-owned.md` says; its table of options says what each one does. Every option but
**Defer the upgrade** applies: Step 1.1 has already deleted the lock. Here every option
that keeps the project's changes (the mark, the merge) also drops drift, and the question
says so:

- in a `CLAUDE.md` section, put back only the repository's additions that do not depend
  on drift, and leave the `Navigation` section as it is;
- in the workflow, remove the drift install, its version pin and the drift version check,
  and any step that runs drift (`drift check`, `drift link`, a bootstrap, a lock merge);
  keep the repository's own steps, triggers and names.

After the answers, preview again; when it exits 0, go on as above. The helper moves the
pin; never write `.okf-drift-version` by hand.

Elsewhere in the repository — another workflow, a pre-commit hook, `.gitattributes`, a
contributor doc — search for `drift` and list each hit for the user. Change only what
they confirm.

## Step 1.3 — Check

Run the gate through `okf-drift:okf-runtime` (gate mode). It must not report `drift.lock
found`, and it must run the newly pinned gate, not the old one. Other findings are not
this part's job. Report them.

## Step 1.4 — Review the concepts (on request)

Ask the user whether to review the existing concepts now. It is optional and can be done
later; it reads every concept, so say how many there are.

The writing rule, which `/okf-write` now applies to every concept: a concept never
restates what the code already says — signatures, defaults, step lists, numbers, field
lists. It names where the fact lives (`code_refs`, and the path or symbol in the prose)
and holds what the code does not say: why, invariants, traps met, conventions, how to
behave. A fact that must be quoted from the code is a dated observation ("on
2026-09-28, …").

For each concept, read it with the code it names and propose one of:

- **keep**: it already follows the rule;
- **cut**: remove the sentences that restate the code, when the rest still stands;
- **rewrite**: restate it as where to look plus why, keeping every invariant, trap and
  reason, and the `description:` in step;
- **correct**: the code contradicts it; the code wins.

Show the proposal per concept, before writing anything. Apply only what the user accepts,
then follow `/okf-write`: `okf-tidy.sh` and the gate.

## Step 1.5 — Hand back

Tell the user what changed: the lock deleted, each file the helper or the hand merge
wrote, the new pin, the drift references found elsewhere and what was done with each,
and the concepts reviewed. Commit these together as the drift removal. Running this part
again on a repository with no `drift.lock`, current integration and a current pin
changes nothing.

# Part 2 — Coding standards pointer

A code reviewer that looks for the repository's standards by file name
(`CODING_STANDARDS.md`, as mattpocock-skills' `/code-review` does) finds none in a
repository whose standards are bundle conventions, and reviews without them. Conventions
are cross-cutting: a convention's `code_refs` name where the lesson was learned, not
every file it governs, so `okf search --for-path` on a changed file does not return it.
The generated `CODING_STANDARDS.md` tells the reviewer to read the conventions indexes in
full, to run `okf search --for-path` on each changed file, and to record a missing rule
with `/okf-write`. It copies no rule, and no `CLAUDE.md` line names it, so it costs
nothing while implementing. A bundle declared `wiki` in `.okf-profile` describes no code:
skip this part.

## Step 2.1 — Install

```bash
python3 "$PLUGIN_ROOT/scripts/okf-integrate.py" --repo-root "$REPO_ROOT" --dry-run
```

Without `--tag` the helper keeps the pin. When it refuses with `requires v0.23.0 or newer`,
run Part 3 instead: the current templates need that pin, and Part 3 installs this file too. Besides `CODING_STANDARDS.md`, it may list
`CLAUDE.md` or the workflow when they carry an older official text; show the user each
named file's new content, as in Step 1.2, and wait for an OK. Then run the same command
without `--dry-run`. Its `project-owned` lines and `official text moved on` notices are handled as in Step 1.2,
**Project-owned items**.

When it refuses with `CODING_STANDARDS.md: customized or project-owned; merge
explicitly`, it wrote nothing. The repository has its own file. Ask the user as **Ask
about an item** in `$PLUGIN_ROOT/skills/okf-setup/references/project-owned.md` says. The
options are **Mark it as the project's** and **Add okf-drift's text**: this part moves no
pin, so there is no upgrade to defer. The project's own rules stay in both; a judgement
rule among them is a candidate convention for `/okf-write`, which you list for the user.

## Step 2.2 — Check

Run the helper's dry run again: it must not name `CODING_STANDARDS.md`, other than as
`CODING_STANDARDS.md: project-owned, skipped`. Commit the file
with the rest of the integration.

# Part 3 — Upgrade the pin

`/okf-migrate` is the one upgrade command. The runtime (gate and recall) prints
`okf-drift X.Y.Z is installed; this repository pins vA.B.C. The user can run /okf-migrate
to upgrade.` when the installed plugin is newer than the pin. The notice changes nothing:
the pinned runtime still runs, and CI runs the pin. Upgrading is this part, run only on
the user's request.

## Step 3.1 — Preview

`VERSION` is the content of `$PLUGIN_ROOT/VERSION`.

```bash
python3 "$PLUGIN_ROOT/scripts/okf-integrate.py" --repo-root "$REPO_ROOT" --tag "v$VERSION" --dry-run
```

It downloads the release's `SHA256SUMS` and writes nothing. When it cannot fetch them,
the installed plugin is not a published release: stop and report it; never pin by hand.

When it refuses a customized item, ask the user about it as **Ask about an item** in
`$PLUGIN_ROOT/skills/okf-setup/references/project-owned.md` says; its table of options
says what each one does. Then preview again; Step 3.2 runs only on a preview that exits
0, and **Defer the upgrade** ends the part here.

Show the user, before anything is written:

1. the pin change: line 1 of `.okf-drift-version` now, and `v$VERSION`;
2. each file a `write …` line names, as in Step 1.2: for `CLAUDE.md` the diff of its
   `Knowledge Bundle` and `Work Loop` sections against the template, for the workflow
   `diff -u` against the template, for `CODING_STANDARDS.md` its new content (Part 2
   says what it is);
3. each `project-owned` line, and for each `official text moved on` notice the consent
   step of `$PLUGIN_ROOT/skills/okf-setup/references/project-owned.md`. A merge the user
   agrees to is part of this upgrade; a refused one leaves the item as it is.

Wait for the user's OK to the whole list.

## Step 3.2 — Apply

This is the only step that moves the pin. Run the same command without `--dry-run`.
Then make the project-owned merges the user agreed to, each with its refreshed mark, and run the dry run once more: it prints no
`write` line and no `moved on` notice for a merged item.

## Step 3.3 — Check and record

Run the gate through `okf-drift:okf-runtime` (gate mode). It must run the new pin and
print no upgrade notice. Findings the new gate adds are the user's to fix, not this
part's; list them.

The gate accepts okf v0.9.0 and v0.9.2, and the workflow installs v0.9.2. Tell the user
which okf their machine runs. Every repository on the machine shares that binary, and a
gate pinned before v0.23.0 fails on okf v0.9.2, so they upgrade it only after the last of
their repositories has moved its pin.

Hand back: the old and new pin, the files written, each project-owned item and what was
done with it, and the gate's result. Running this part again changes nothing.

# Part 4 — Links outside the bundle

A concept cites a repository file outside the bundle (an ADR, a design note, a source
file) with a plain relative link, `[ADR](../../docs/adr/0002.md)`: clickable on GitHub and
in an IDE, and external for OKF v0.3 §6. okf v0.6.0 accepted the angle-bracket form
`[ADR](<../../docs/adr/0002.md>)` that this plugin used to recommend; okf v0.9.0 keeps the
brackets in the path and reports the link broken. The gate checks these links itself: the
target must exist inside the repository; a `<…>` destination and link syntax inside a code
span fail (okf parses a link inside a code span too). See
`docs/adr/0003-links-outside-the-bundle.md` in the plugin.

This part runs only once the pin is at the release that ships it, so after Part 3 moved
it, or on a pin already that new. A pinned gate older than that release fails the plain
form these steps write (okf v0.6.0 reports it as a broken concept link), so a consumer
that defers the upgrade keeps its links as they are: skip this part and say why.

The sign is read with the installed plugin's gate, not the pinned one: a pin older than
this part's release does not check these links yet. From the repository root, with any
okf on `PATH`, the launcher's development root runs the installed copy:

```bash
OKF_DRIFT_ROOT="$PLUGIN_ROOT" sh "$PLUGIN_ROOT/scripts/okf-shim.sh" --repo-root "$REPO_ROOT" okf-check.sh knowledge
```

## Step 4.1 — Rewrite the angle brackets

```bash
sh "$PLUGIN_ROOT/scripts/okf-links.sh" knowledge
```

It rewrites every `](<dest>)` in a concept to `](dest)`, a space as `%20`, and prints one
line per file, `<file>: N link(s) rewritten`. A parenthesis becomes `%28` / `%29`. It leaves `index.md`, the log archive,
fenced blocks and code spans alone. A second run prints nothing. It runs from
`$PLUGIN_ROOT`, not through the pinned launcher: it is a one-off migration helper.

## Step 4.2 — Links inside a code span

The gate names each one: `<concept>: link syntax inside a code span, [..](<href>)`. Each
is an example of link syntax in prose, and its fix needs a reader. Read the sentence and
propose, per link, one of:

- move the example into a fenced block, when it is a block of its own;
- keep the code span and break the link syntax, `[text] (url)` or `[text]`, when the
  sentence only names the form; the gate accepts it;
- when the target looks rewritten by a tool into a bundle path that does not exist
  (`../../knowledge/incidents/url` for an example that said `url`), restore the original
  placeholder as well.

Show every proposal before writing it. Apply what the user accepts.

## Step 4.3 — Check

Run the installed plugin's gate again, with the command above. It must print neither sign
line. A
`link <href> — no such file in the repository` or `link <href> leaves the repository` is a
citation that was already wrong: list each for the user, who fixes the path or drops the
link.

Leave the rewritten concepts for the user to commit with the rest of the upgrade. The pinned gate runs at the
end of Part 5 when that part applies, else now, through `okf-drift:okf-runtime` (gate
mode): it must pass too.

# Part 5 — Format OKF v0.3

OKF v0.3 (`SPEC.md` in open-knowledge-format/open-knowledge-format) changes how a path is
read: a path field without a leading `/` resolves from the folder of the file that holds
it (§6), not from the bundle root. Bundles of this plugin wrote a repository file in
`sources` from the repository root (`resource: docs/x.md`), which v0.3 reads as
`knowledge/<dir>/docs/x.md`. v0.3 also adds bundle metadata to the root index (§8.1) and
`superseded_by` on a deprecated concept (§5.4). From this release the gate requires
`okf_version: "0.3"` with a `title` and a `description`, and fails a source written from
the repository root. See `docs/adr/0003-links-outside-the-bundle.md` in the plugin.

An index row is `- [title](/path.md) - description`, with a hyphen, in the OKF
specification (§8). This plugin wrote a long dash until 0.24.0, and okf skips such a row
without a word: it never compared its description.

Run this part only on a pin at **v0.24.0** or later (after Part 3): an older gate does not
read a row with a hyphen and reports every concept as not listed.

## Step 5.1 — Rewrite

```bash
sh "$PLUGIN_ROOT/scripts/okf-format.sh" knowledge
```

It sets `okf_version: "0.3"`, rewrites each `resource:` that names a repository file from
the repository root into the path relative to the concept, and adds `superseded_by` to a
deprecated decision whose body links its successor. In each `index.md` it gives the rows the
hyphen and leaves the rest of the row, the examples in a fence and the log archive as they
are. One line per change; a second run
prints only the reminders of Step 5.2. Like `okf-links.sh`, it runs from `$PLUGIN_ROOT`.

## Step 5.2 — Title and description

When it prints `no title: yet` or `no description: yet`, propose both from the bundle's
own index prose and the repository's name, in the language the bundle is written in: a
title of a few words, and one line saying what the bundle holds. Show them, wait for the
user's words, then write them in the root `index.md` frontmatter right after
`okf_version`, double-quoted like it.

## Step 5.3 — Check

Run the installed plugin's gate (the command in Part 4). Read what it prints:

- `okf_version`, `title`, `description`: none must remain.
- `names a repository file from the repository root`: a value `okf-format.sh` could not
  rewrite (a flow-style `sources: [...]` list, an unusual quoting). Rewrite it by hand,
  relative to the concept.
- `deprecated but no superseded_by:`: a deprecated decision whose successor the body does
  not link. Read it, propose the successor, and write both the field and the `Superseded
  by` line once the user confirms.
- `N concept(s) with a sources path unresolved in this checkout`: a warning, not a
  failure. List it for the user (`OKF_VERBOSE=1` prints each path): a submodule the
  checkout did not fetch and a private note are fine; a moved file is fixed or dropped.
- `superseded_by: without status: deprecated`: the field means something only on a
  deprecated concept. Ask the user whether the concept is retired (set `status:
  deprecated`) or not (remove the field).
- `superseded_by <x> — no such concept in the bundle`, or an okf error on another path
  field (`executor.resource`, `computation`): the path names nothing; ask the user for the
  right one.
- `listing for <x> differs from concept description`, or `row for <x> carries a
  description that is not the concept's`: okf now reads the row. Run `okf-tidy.sh` through
  the launcher; it copies the concept's description.
- `duplicate row for <x>`: `okf create` wrote a `* [..](x.md)` row beside the plugin's own,
  which older gates did not read. Delete one of the two.
- Other warnings are not this part's job.

Check each `superseded_by` that Step 5.1 added: it names the decision the body links,
which may not be the one that replaced it. Show each to the user.

Then run the
pinned gate through `okf-drift:okf-runtime` (gate mode), which must pass, and leave the
bundle for the user to commit with the rest of the upgrade.

# Part 6 — Drop the state files

Bundles before 0.23.0 carry `project/state.md` and `project/state-evidence.md`. What works
is in the code, what is missing is an issue, and the measurement behind a choice belongs in
its decision, so the two files are a second copy that goes stale and conflicts between
branches. Work still owed is often recorded only there: this part moves it before it
deletes anything. See `docs/adr/0004-no-state-file-and-no-log.md` in the plugin.

Run it on a pin at v0.23.0 or later (after Part 3): an older gate fails a decision whose
only link outside `decisions/` was the state file.

## Step 6.1 — Sort every item

Read both files whole. Put each item, and each sentence of its evidence that says something
of its own, in one group:

- **Issue**: missing, owed (a run on a device, a check not yet done) or known broken. Search
  the open and the closed issues first. An open one that covers it: name it. Owed work under
  a closed issue is tracked nowhere: it needs a new one. Verify in the code that the item is
  still true.
- **Decision**: a measurement or an observation that settled a choice, and that the decision
  does not hold yet. It goes there with its date.
- **Playbook, setup or convention**: a trap or a procedure written nowhere else.
- **Drop**: the code, a test, the specification, an issue or a PR already says it. Say which.

A concept that sends the reader to "the branch's log entry" for a fact gets the fact itself.

## Step 6.2 — Ask

Show the user the first three groups item by item, with the text you propose for each issue
and each decision, and the last group as a count with its list. Ask two things:

1. which issues to open. Opening one publishes it: open none without a yes;
2. whether the issue tracker is where they look for what is missing. If it is not, keep a
   `project/state.md` with the first group only, one line per item, under 100 lines, and
   delete just `state-evidence.md`.

Change nothing before the answers.

## Step 6.3 — Apply

1. Open the agreed issues and write the agreed edits to the concepts.
2. Delete the files with `git rm`, and their rows in the root `index.md` and in
   `project/index.md`.
3. Find what still points at them: `git grep -n 'project/state\|state-evidence'`. In a
   concept, delete a link that was there only for the gate; when it told the reader
   something, point it at the test, the issue or the concept that says it now. A concept
   left with no link in or out is an orphan for okf: link what a reader would follow next.
4. Outside the bundle, the `Navigation` section of `CLAUDE.md` is the project's own and the
   helper never rewrites it: propose the template's text. Do the same for a script, a test
   or a doc that names the files, and for any instruction to run `okf-log.sh`. Leave the log
   archive as it is.

## Step 6.4 — Check

Run `okf-tidy.sh` through the launcher, then the pinned gate (`okf-drift:okf-runtime`, gate
mode): it must pass. Hand back the issues opened, the concepts that gained a fact, what was
dropped and where it is still written, and the files to commit. A second run finds no state
file and changes nothing.
