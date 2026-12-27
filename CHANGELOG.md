# Changelog

All notable changes to this project are documented here.

The format is [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) with three segments.
`VERSION` at the repository root is the single source of truth; the release workflow
refuses a tag that disagrees with it or with `.claude-plugin/plugin.json`.

## [Unreleased]

## [0.24.0] - 2026-12-27

Index rows take the form of the OKF specification, `- [title](/path.md) - description`. The
plugin wrote a long dash after the link, and okf skips such a row without a word, so it never
compared those descriptions.

### Changed

- **The scaffold and `okf-tidy.sh` write index rows with a hyphen.** A row already there
  keeps its own dash. A new bundle needs a pin at v0.24.0 or later: an older gate does not
  read these rows.
- **The gate and `okf-tidy.sh` read more forms of a row**: the hyphen, the long dash of older
  bundles, and `* [title](file.md) - description`, which `okf create` writes. A bundle that
  holds both for one concept now fails with `duplicate row`: delete one.

### Added

- **`/okf-migrate` Part 5 converts the long dash** with `okf-format.sh`, in index rows only.

### Fixed

- The gate's header, `okf-quirks.md` and `/okf-setup` said that okf never compares an index
  row with its concept. It does, as a warning, when the row has a hyphen, an en dash or a
  colon after the link. okf-agent-memory#77 asks for a flag that fails on it.

## [0.23.0] - 2026-12-26

The bundle holds only what the code, the issue tracker and git do not say. ADR 0004 records
the choice and the measurements behind it.

### Removed

- **The state files.** `/okf-setup` no longer writes `project/state.md` and
  `project/state-evidence.md`, and the gate no longer asks for the three lists. What is
  missing, owed or known broken is an issue. A repository with no curated issue tracker may
  keep a `project/state.md`: the gate warns when it passes 100 lines.
- **The log.** No scaffold, skill or gate writes or asks for a `log.md` or a log entry, and
  `okf-log.sh` is gone. An existing `log.md` and `log/` stay as an archive that the gate does
  not judge, frozen or not. The story of a change is its commit and its PR; a measurement
  that settles a choice goes in the decision. `/okf-migrate` loses its log part.
- **The rule that a decision must link outside `decisions/`.** On one consumer 40 of 88
  decisions met it with a link to a state file. okf still asks every concept for one link.

### Changed

- **okf v0.9.2.** The gate accepts v0.9.0 and v0.9.2, and the CI template installs v0.9.2,
  which fixes okf-agent-memory#69 and #70. v0.9.2 warns on a path field that leaves the
  bundle; the gate drops the warning for a path it judges itself. Upgrade a machine's okf
  only after its repositories have moved their pin: an older gate reads those warnings as
  failures.
- **The integration helper requires a pin at v0.23.0 or later**, for the same reason: it
  refuses to install the current workflow and sections beside an older gate.
- **The change hint counts only the `code_refs` that name a file.** A directory moves with
  every commit below it, so it hinted on almost every hit.
- The `CLAUDE.md` sections say where each fact lives, and send an agent to the open issues
  for what is missing.

### Added

- **`/okf-migrate` Part 6 — Drop the state files.** It sorts every item into issue, decision,
  playbook or already said elsewhere, asks before it opens an issue or deletes a file, then
  repairs the links. The parts are renumbered: drift 1, coding standards 2, pin 3, links 4,
  OKF v0.3 5.

## [0.22.0] - 2026-12-09

### Changed

- **A plan names the concepts it relied on.** Work Loop, Context step: a plan, a spec or
  a ticket lists every concept it relies on under **Knowledge consulted**, each with its
  path and what it settles, or `none` with the terms searched. The list reaches the
  implementer with the ticket, and a count of tickets that carry it shows whether
  planning runs recall.
- **The bundle's decisions are read as ADRs.** The Knowledge Bundle section says so:
  where a skill or another file sends an agent to `docs/adr/` (mattpocock-skills'
  planning skills do by default), it reads `knowledge/decisions/` too. In a repository
  with no `docs/adr/`, a new decision is recorded through `/okf-write` instead of
  starting that directory; a repository that keeps both is left to its owner.
- A repository on the official `CLAUDE.md` sections takes both texts at its next
  `/okf-migrate`; a project-owned section gets the `official text moved on` notice.

## [0.21.0] - 2026-11-23

### Changed

- **Bundles are OKF v0.3** (`SPEC.md` in open-knowledge-format/open-knowledge-format). The
  gate requires `okf_version: "0.3"` with a `title` and a `description` in the root
  `index.md` (§8.1), and names `/okf-migrate` on an older version. It accepts okf v0.9.0
  only: v0.6.0 implements OKF v0.2 and now warns. The scaffold writes the new root.
- **A repository file in `sources` is cited relative to the concept**, as a link is
  (`resource: ../../GLOSSARY.md`). OKF v0.3 §6.2 resolves a path field without a leading
  `/` from the file's folder, so the v0.2 form written from the repository root
  (`resource: GLOSSARY.md`) now names a file inside the bundle: the gate fails it, with
  the rewrite. The form is known by its first segment at the repository root, so a file
  the checkout lacks (a submodule not fetched) is judged the same in every checkout. okf v0.9.0 reports the relative form as an escape error, which the gate
  drops, keyed by field so another field's finding on the same path stays. A source the
  checkout lacks (a submodule not fetched, a private note, a moved file) is one grouped
  warning, never a failure (`OKF_VERBOSE=1` lists them); a value with a space is a
  descriptor, never checked. Block and flow-style `sources` lists are both read, and a
  trailing YAML comment is not part of the path. A CRLF root index still reads.
- **`superseded_by`** (§5.4): allowed only beside `status: deprecated`, required on a
  deprecated decision beside its `Superseded by` line, and it must name a concept in the
  bundle (checked by the gate, so okf v0.6.0 does not pass a broken one). Templates and `/okf-write` say so.

### Added

- **`/okf-migrate` Part 6 — Format OKF v0.3**, after Part 4 moved the pin. The new
  `okf-format.sh` sets `okf_version`, rewrites each repository-root `resource:` relative to
  the concept (only under `sources` or a top-level `resource`, fragment and encoding kept),
  and adds `superseded_by` to a deprecated decision whose body links its successor. It
  writes each file beside itself and renames it, refuses a symlink leaving the
  repository, and refuses a root whose frontmatter is not LF and closed rather than
  stacking a second one. The agent proposes the bundle's title and description. A dry
  run of Part 6 by an agent on a copy of margins took the gate from 26 failures to green;
  on software-revolution the script rewrote 363 sources, submodule paths included.
- ADR 0003 covers path fields and why a missing source warns while a missing link fails.

## [0.20.0] - 2026-11-23

### Added

- **okf v0.9.0 is accepted next to v0.6.0.** The gate now warns only on an okf version it
  was not measured against, and the plugin's CI runs every real-okf step on both. The CI
  template, the README and `/okf-setup` install v0.9.0. `references/okf-quirks.md` was
  re-measured on v0.9.0 side by side with v0.6.0, on scratch bundles and on copies of three
  real bundles. It now records:
  - what changed: a missing `type:` or a `README.md` is skipped, `superseded_by` is a graph
    edge, a bad `scopes:` exits 2, and okf reports an unknown status twice;
  - what v0.9.0 added that the plugin does not use: `--drift-git`, `trust_tier`,
    `x-okf-memory-protected` and `okf changes`. ADR 0002 says why.
- **Links to repository files outside the bundle are checked by the gate**
  (`docs/adr/0003-links-outside-the-bundle.md`). For OKF v0.3 §6, a plain relative link
  such as `[ADR](../../docs/adr/0002.md)` is external and valid. Neither okf version
  accepts one: v0.6.0 reports a `.md` link as broken, and v0.9.0 reports every such link
  as an error. The gate drops okf's finding on these links and checks each one itself: the
  target must exist inside the repository. The gate now also refuses:
  - an angle-bracket destination `[t](<…>)`. v0.9.0 keeps the brackets in the path
    (okf-agent-memory#69). This is the form the plugin recommended before;
  - link syntax inside a code span, which okf parses as a link.

  An encoded `%2F` is not a path separator, so `../../docs%2Fa.md` names no file. When
  okf's only findings were on these links, the gate also ignores okf's failed verdict and
  exit status, unless okf's JSON carries a stale count or any field the gate was not
  measured to read. okf-agent-memory#70 asks okf to follow §6; once a release accepted by
  the gate does, the gate's own check can go.
- **`/okf-migrate` Part 5 — Links outside the bundle**, run after Part 4 moved the pin: a
  gate pinned to an older release reads the plain form as broken on okf v0.6.0. The new
  `okf-links.sh` rewrites every angle-bracket destination in the concepts to the plain
  form, a space or a parenthesis percent-encoded, writing each file beside itself and
  renaming it into place (a symlinked concept is written at its target). Index files, the
  bundle's `log/` folder, dot-directories, fenced blocks and code spans are left alone. The
  agent proposes a fix for each link inside a code span. A dry run on a copy of the margins
  bundle rewrote 17 links in 12 concepts and fixed one code-span link by hand; the gate
  then passed on both okf versions.
- `GLOSSARY.md` defines **okf binary**, **format version** and **plugin pin**.

### Changed

- The gate prints once a finding that okf v0.9.0 reports both as a warning and as a gate
  finding (an unknown `status`).

## [0.19.2] - 2026-11-11

### Fixed

- **A repository whose gate is `knowledge.yaml` gets a `CLAUDE.md` section that names it
  (#31).** `okf-integrate.py` kept the gate under its real name but wrote the Knowledge
  Bundle section from the template, which names `.github/workflows/knowledge.yml`: the
  section's fallback pointed an agent at a file the repository does not have, and when
  the owner corrected the name the helper refused the whole run as a customized section.
  The helper now writes the section with the repository's gate name, and compares an
  existing section after mapping that name back to the template's, so an official text
  naming either upgrades in place. The official digests, the `templates/official/`
  archive and the digest a project-owned mark records stay those of the template text,
  so a marked `.yaml` section that records the current text gets no `moved on` notice.
  A `.yml` repository is unchanged.

## [0.19.1] - 2026-11-11

### Changed

- **`/okf-migrate` and `/okf-setup` explain the run and each question in plain words.**
  An owner upgrading a consumer from v0.18.0 to v0.19.0 could not follow the questions:
  they named the helper's terms (customized, bare mark, digest, base) and never said what
  the upgrade does, what each file is for, why the helper stopped, what a mark is, or what
  each option makes of the file. `skills/okf-setup/references/project-owned.md` now holds
  the one text for both: **Explain the run** (the pin move, what the release brings from
  `CHANGELOG.md`, each managed item with its role, and that each answer is applied when
  the user gives it while okf-drift's own writes and the pin wait for the final OK) before
  the first question, and **Ask about an item** (role, why the helper
  stopped, what the project changed and what okf-drift changed since the project's base,
  the mark, and each option now and at the next upgrade, with a worked example) for every
  question on one item, and one table of options that every asking step points to. The
  base is found in a scratch copy, so the project's file gets a mark only after the user
  chooses one. Parts 2, 3 and 4 of `/okf-migrate` and `/okf-setup` Step 3 point to it.

## [0.19.0] - 2026-11-11

### Added

- **Project-owned integration items.** `okf-integrate.py` refused the whole run at the
  first managed item a consumer had adapted, so the consumer never received a new
  generated file: alvistar/margins, with an adapted `Knowledge Bundle` section and a
  `knowledge.yaml` gate, could not get v0.18.0's `CODING_STANDARDS.md`. The owner now
  marks an adapted item once, `<!-- okf-drift: project-owned sha256=<digest> -->` in
  Markdown or `# okf-drift: project-owned sha256=<digest>` in YAML, recording the
  official text it adapted. The helper skips a marked item (`<item>: project-owned,
  skipped`) and installs the rest; when the official text has moved on, it prints the new
  mark and the diff between the two official texts, from an archive of every recognized
  official text (`skills/okf-setup/templates/official/`). `/okf-setup` and `/okf-migrate`
  show that diff, propose a merge, and edit the item only with the user's consent. A
  customized item without the mark is still refused, and so is a mark that records no
  official text of its own item (the refusal of a bare mark names the closest one), or a
  kept item that still runs a legacy script the same run removes.
- **An upgrade notice, and `/okf-migrate` as the one upgrade command.** A consumer whose
  pin lagged the installed plugin got no sign of it. The launcher run from an installed
  plugin newer than the pin now prints `okf-drift X.Y.Z is installed; this repository
  pins vA.B.C. The user can run /okf-migrate to upgrade.` on gate and recall; the pinned
  runtime still runs, the exit status is unchanged, and CI prints nothing. `/okf-migrate`
  Part 4 previews the pin change, every generated file (`CODING_STANDARDS.md` included)
  and each project-owned notice with its consent step, waits for an OK, applies, runs the
  gate and writes the log line.

## [0.18.0] - 2026-11-11

### Added

- **`CODING_STANDARDS.md`, a pointer for a code reviewer.** A reviewer that looks for the
  repository's coding standards by file name (`/code-review` from mattpocock-skills) found
  none in a repository whose standards are bundle conventions, and missed bugs a
  convention covered. `okf-integrate.py`, run by `/okf-setup` and `/okf-migrate`, now
  writes a short generated `CODING_STANDARDS.md` at the root: read the conventions
  indexes in full and apply every convention the diff matches, run `okf search
  --for-path` on each changed file, keep mechanical rules in lint or CI, and record a
  missing rule with `/okf-write`. It copies no rule, and no `CLAUDE.md` line names it.
  A customized or project-owned file is refused until it holds the generated text
  verbatim. The `wiki` profile gets none.

### Fixed

- **The gate skips dot-directories under the bundle, like `okf validate`.** A tool's
  state folder inside a bundle (ingestor's `.ingestor/`) was read as concepts: 172 files
  gave 407 FAILs on a wiki `okf validate` called conformant. Also released on the 0.11
  line as v0.11.1.

## [0.17.0] - 2026-10-24

### Changed

- **New decisions take a MADR-inspired body.** The decision template in both scaffolds
  (`templates/` and `templates-wiki/`) replaces Context / Decision / Reasoning /
  Alternatives considered / Consequences with MADR's minimal sections: Context and
  Problem Statement, Considered Options (each with the reason it lost), Decision Outcome
  ("Chosen option: …, because …"), Consequences and an optional Confirmation. Decision and
  Reasoning no longer repeat each other, and an agent reads the options at a glance. The
  OKF frontmatter, the `draft|stable|deprecated` status, the supersession rule, the
  permanent slug filenames (no `NNNN` prefix: a path is an OKF id and renumbering after a
  parallel branch would break links) and `## Related` are unchanged. Existing decisions
  keep their shape; the gate does not check body headings, so both shapes pass.

## [0.16.1] - 2026-10-15

### Fixed

- **A renamed branch keeps its one log entry** (#25). `okf-log.sh add` matched an
  entry by its folder slug before its `okf-log branch:` comment, so after a
  `git branch -m` it created a second entry in silence. Now an entry whose comment records
  this branch is reused whatever its slug, one that records a former name in the branch's
  reflog is reused and re-tagged with the new name, and one that records a branch no ref
  names any more makes `add` refuse with its path: `--entry <path>` keeps it (and
  re-tags it), `--slug <slug>` starts a new one.

## [0.16.0] - 2026-10-15

### Changed

- **`/okf-write` is model-invocable.** The `CLAUDE.md` Grow step and read-repair tell the
  agent to write through `/okf-write`, but the skill was manual only, so the agent could
  not load the writing rule or run `okf-log.sh` and `okf-tidy.sh` through the pinned
  launcher, and the gate failed on the missing log line. The skill writes local files
  and never commits or pushes by itself. `/okf-setup`, `/okf-migrate` and
  `/okf-read` stay manual.

### Fixed

- **The launcher selftest passes on macOS.** It built its expected paths from the
  unresolved temp directory, so `/var/…` never matched the `/private/var/…` that the
  scripts print, and seven tests failed. It now resolves the temp directory first.

## [0.15.0] - 2026-10-15

A drift signature changes whenever the bound code changes, but a function can change
without what it does changing: on the reference consumer 62% of signature changes were a
re-stamp alone, and freshness-checked recall never returned a STALE concept in 49 calls.
This release removes drift. The code is the source of truth; the bundle holds what the
code does not say. ADR 0002 records the choice and its measurements.

### Removed

- **drift.** The gate no longer runs `drift check`; its coverage warning ("no tracked
  target") and `OKF_REQUIRE_TRACKING` are gone with it. `okf validate --drift`, okf's own
  check for a dead `code_refs` path, stays.
- `okf-restamp.sh`, `okf-lock-merge.py` and `okf-drift-bootstrap.sh`, and the re-stamp
  rule in `/okf-write`. A release's `SHA256SUMS` no longer has to carry the bootstrap.

### Added

- **Change hint.** `okf-recall.sh` prints, under a hit whose `code_refs` were touched by
  commits after the concept's last commit, how many and the last one. It is counted from
  the commit, not from `last_updated`, which cannot order two commits of one day. It
  obliges nobody to do anything.
- **Read-repair.** When a concept an agent relies on contradicts the code, the code wins;
  the agent fixes the concept with an ordinary `/okf-write` edit if it is writing the
  repository, and says so in its answer otherwise.
- **Writing rule** for every concept: never restate what the code says (signatures,
  defaults, step lists, numbers, field lists); name where it lives and say why.
- The gate fails while a `drift.lock` is left: `drift.lock found: drift is no longer used,
  run /okf-migrate`.
- `/okf-migrate` explains moving a repository off drift: delete `drift.lock`, update the CI
  workflow and the `CLAUDE.md` sections (through `okf-integrate.py`, which now accepts the
  v0.14.0 templates as official), re-pin, and review the concepts against the writing rule.

### Changed

- Recall prints two signals per hit, `status · review`; the tracking signal and STALE are
  gone.

## [0.14.0] - 2026-10-12

Every PR wrote the bundle's `log.md`, so merging one PR conflicted every other open PR:
on 2026-10-12 the log conflicted in 5 of 8 branch merges on the reference consumer, and
`drift.lock` in 1 of 8. `merge=union` does not help, because GitHub still reports the PR
as conflicting. This release gives each branch its own log file and a resolver for the
lock. ADR 0001 records the choice.

### Added

- **Log entries.** Each branch writes one log entry,
  `knowledge/log/<YYYY-MM-DD>-<slug>-<4 hex>/log.md`, with the same `## YYYY-MM-DD`
  headings as the old log, newest first. okf v0.6.0 treats a nested `log.md` as reserved,
  so an entry is never a concept or a search hit.
- `okf-log.sh add`, the one writer of a branch's log entry. It reuses the entry the branch
  added since its merge-base with `origin/HEAD` (or `--base`; it prints the ref it used),
  committed, staged or untracked, even on a later day; ignores a parent branch's entry,
  even one with the same slug (`bob/fix` stacked on `alice/fix`): an entry it names from
  the branch records the full branch name in a `<!-- okf-log branch: … -->` comment above
  its first heading, and is reused only on that branch (an entry without the comment, such
  as the setup entry or a `--slug` one, is matched by slug); and refuses, asking for `--slug` or `--entry`, on a detached HEAD, the default branch,
  more than one candidate, a missing base ref or a shallow clone. `/okf-write`,
  `okf-restamp.sh` (both modes) and the scaffold all write through it. Through the
  pinned launcher, `okf-restamp.sh` gets `okf-log.sh` from the same release
  (`OKF_DRIFT_SHIM`).
- `okf-log.sh split` makes the root `log.md` the **frozen log**: it appends a pointer to
  `log/` and a marker with the split date and the sha256 of every byte above it (line
  endings normalized to LF). It is idempotent; `split --refreeze` re-hashes a deliberate
  fix to old history.
- `okf-lock-merge.py` resolves a conflicted `drift.lock` while git is stopped on
  `git merge main` or on a commit replay of `git rebase main` / `git pull --rebase`. It
  starts from main's lock and replays the bindings the branch added, removed or modified;
  one removed on one side and changed on the other is dropped and reported. The lock is
  written byte-for-byte as drift writes it, then `drift check` runs: a branch re-stamp
  whose target main also changed comes out stale. It refuses, writing nothing, any other
  git state (a merge recreated by `--rebase-merges`, `git am`, an autostash conflict,
  cherry-pick, revert), a missing or deleted lock, a lock that is not `version = 1`, a
  duplicate binding (exit 1). A missing drift is unusable, and a drift crash restores the
  working lock (both exit 2).

### Changed

- **`/okf-migrate` has a new job:** it moves an existing bundle to the split layout
  (`okf-log.sh split`, then `log/`). It writes nothing else, works on both profiles and is
  a no-op on a bundle already split.
- **New bundles start split.** `/okf-setup`'s scaffold freezes the root `log.md` and
  writes the "Created" line in the first log entry, `log/<date>-setup-<hex>/log.md`; a
  forced re-run adds no second line. `/okf-setup` now pins v0.14.0.
- **The gate** fails a root `log.md` with no frozen-log marker (naming `/okf-migrate`),
  any change to the frozen history on any day, and text below the marker (naming the log
  entry to use instead); it fails a log entry heading that is not a bare ISO date. A CRLF
  checkout of unchanged history passes. It fails a `drift.lock` with git conflict markers
  before running drift, and names `okf-lock-merge.py`.
- The `CLAUDE.md` Knowledge Bundle and Work Loop sections name the frozen log, the log
  entry, `okf-log.sh add` and `okf-lock-merge.py`; the gate workflow's header says a
  v0.14.0 pin needs `/okf-migrate`. `okf-integrate.py` accepts the v0.12.0–v0.13.0
  section bodies and the v0.13.0 workflow, so a consumer carrying them upgrades in place.
- `/okf-write`, `/okf-read`, the populate and resync prompts, `okf-quirks.md` and the
  README send every new line to the branch's log entry; none tells anyone to edit the
  root `log.md`.

### Removed

- The mex → OKF conversion: the old `/okf-migrate` skill text, `scripts/okf-migrate.py`
  and their README rows. Nobody uses mex any more. `okf-integrate.py` stays, because
  `/okf-setup` uses it.

### Notes

- **Upgrading a consumer.** Do these in order, and commit them together:

  1. Update the plugin.
  2. `okf-pin.sh v0.14.0` (or `/okf-setup`'s integration helper with `--tag v0.14.0`,
     which also upgrades the `CLAUDE.md` sections and the gate workflow).
  3. `/okf-migrate`: it freezes `knowledge/log.md` and creates `knowledge/log/`.
  4. Drop `merge=union` for `log.md` from `.gitattributes`, and any workflow that
     union-merges the log.
  5. Run the gate.
  6. Commit everything together: the pin, the frozen `log.md`, `log/`, and the
     integration changes.

  A bundle pinned to v0.14.0 without step 3 fails the gate, `/okf-write` and
  `okf-restamp.sh`, each naming `/okf-migrate`.

## [0.13.0] - 2026-10-08

### Changed

- **okf pinned to v0.6.0** (was v0.3.0) in the CI template, the plugin's own CI, the
  README and `/okf-setup`. okf v0.6.0 needs Go 1.26, so both workflows set
  `go-version: '1.26'`. The gate's "measured against" warning now names v0.6.0, so a
  consumer still installing okf v0.3.0 gets one warning, not a failure.
  `/okf-setup` (`okf-integrate.py`) replaces a `knowledge.yml` written by plugin v0.5.0
  through v0.12.0 in place. The v0.7.0–v0.12.0 digest was missing from its accepted list
  and is now added. A customized workflow still has to be merged by hand.
- **Behaviour change for consumers, from okf itself (v0.4.1):** `okf validate --drift`
  now warns about a concept that is missing from its parent `index.md`, and the gate
  treats okf warnings as failures. The gate already failed such a concept on its own, so
  a bundle that passed before still passes. Under v0.6.0 the same concept is reported
  twice instead of once.
- `references/okf-quirks.md` re-measured on v0.6.0 against v0.3.0 side by side. What
  changed is marked in place: the unindexed-concept warning, `okf create --help`
  (prints help instead of creating `--help.md`), `okf create`'s new flags, the search
  scopes, and the symlinked bundle root. The rest held.

### Added

- The gate warns on every concept whose `stale_after` falls within the next 30 days
  (`OKF_REVIEW_WINDOW_DAYS`; a value that is not a whole number exits 2). okf fails a
  concept on its `stale_after` day, and the scaffold stamps every concept with the same
  +3 months, so without notice a whole bundle turns red on one day. Measured with a
  90-day window on the reference wiki consumer: 27 concepts due in December.
- Recall labels such a concept `review due <date>`.
- The gate fails, before calling okf and with the cause named, on a bundle root that
  resolves outside its parent directory (a `knowledge -> /elsewhere` symlink). okf v0.6.0
  refuses one without printing JSON, and v0.3.0 loaded it as an empty bundle.

### Fixed

- Recall searches `--scope project` only. Since okf v0.5.0, `okf search` also searches
  `~/.okf`, `/etc/okf` and `.okf/vendor/`. A hit from one of those has no file in the
  bundle and no drift verdict. Measured: one `user:` hit made recall refuse every
  result and exit 2. The flag is passed only when `okf search --help` lists it, so a
  machine still on okf v0.3.0, which rejects it, keeps a working recall.
- Review dates are judged on the UTC date in both gate and recall, as okf judges them
  (measured: okf v0.6.0 passed a concept due on the local date east of UTC). An
  impossible `stale_after` (`2026-13-01`, which okf compares as text and never expires,
  or a year below 1000) FAILS the gate and reads `review date invalid` in recall. A
  set-but-empty `OKF_REVIEW_WINDOW_DAYS`, as an unset CI variable gives, means the
  default 30. The symlinked-root check ignores an exported `CDPATH`.
- Recall called a concept `review current` on its `stale_after` day. okf (v0.3.0 and
  v0.6.0) and the gate already treat that day as expired, and recall now does too.

## [0.12.0] - 2026-10-08

Measured on the reference consumers' Claude sessions (about 150, 2,264 gate runs): 55% of
drift flags ended in a re-stamp with nothing changed, a third of one consumer's `log.md`
was re-stamp prose, and three scripts plus the CI and version files took 23% of all
re-stamps. This release moves the mechanical part out of the model.

### Added

- `okf-restamp.sh <doc> <anchor> "<what you read>"`: re-stamps one anchor the gate
  flagged and writes its line under today's heading in `log.md`. It refuses an anchor
  that is not stale, an identity drift does not hold, and a note too short to say what
  was read.
- `okf-restamp.sh --format-only`: for every stale anchor, finds the version of the file
  the binding was signed against (its signature recomputed by `drift link` in a scratch
  repository). It re-stamps, with one log line for the sweep, only when the file is in a
  language drift hashes raw (C, C++, Objective-C, Swift, Kotlin, C#, Dart) and its lines,
  blank ones included, changed only in indentation or trailing whitespace. Files with
  backslash continuations or multi-line, raw or verbatim strings are refused. The log
  line is written before the links, and a failed link is taken back out of it. The rest it lists as needing
  reading. It never settles a language drift parses (Rust, Python, TS/JS, Go, Zig, Java):
  drift already ignores formatting there, so what it flags is a token change. A wider
  first draft (whitespace inside lines, trailing commas, import order) re-stamped 23
  meaning changes an independent review built against real drift, such as `(x,)` →
  `(x)` and `x-- - y` → `x - --y`. A second review added C# `@$"` strings, Scala
  indentation and a blank line before a block. All are kept as selftests that must stay
  unsettled.
  `--compare <path> <old> <new>` prints the verdict for two versions of a file.
- `okf-tidy.sh`: sets `last_updated` on every concept that differs from `HEAD`, rewrites
  index rows whose description is not the concept's, and adds a new concept's missing
  row. `stale_after` stays the writer's call.
- `/okf-write` Step 2: high-churn files (build/run scripts, CI workflows, `VERSION`,
  manifests) are never bound. They are listed in `code_refs` with a `stale_after`, and a
  claim whose truth lives in one is written as a dated observation.

### Changed

- **Recall marks a drifted concept STALE in place** instead of withholding it in a
  separate block. Of about 84 recalls in those sessions, 5 withheld anything, and the
  concept was worth reading beside the code each time. A doc whose only fault is a dead
  link is labelled `BROKEN LINK`, not STALE.
- **Recall without drift searches and says so.** With no `drift` on PATH or no
  `drift.lock`, it prints a warning first and labels every hit `drift not run`, where it
  used to exit 2. A drift that ran and failed is still exit 2.
- The bootstrap no longer binds shell scripts. It reports them as high-churn, to be
  hand-linked only when a concept describes their logic. Existing bindings are untouched.
- The gate prints `okf-restamp.sh '<doc>' '<anchor>' '<what you read>'` as the repair. When
  more than one anchor drifted, it says once to run the format-only sweep first.
- The gate's coverage and discoverability lists show 8 names and a count;
  `OKF_VERBOSE=1` lists them all.
- `/okf-write`, `/okf-read`, `okf-runtime` and the `CLAUDE.md` sections describe the
  helpers. `okf-integrate.py` accepts the v0.9.0–v0.11.0 `Knowledge Bundle` and
  v0.10.0–v0.11.0 `Work Loop` bodies, so consumers carrying them upgrade in place.

### Notes

- The helpers run through the pinned launcher, so a consumer gets them only after
  re-pinning to the release that ships them. An older pin has no digest for them, and the
  launcher refuses to run them.

## [0.11.0] - 2026-09-29

### Added

- **Profile `wiki`**, for a bundle that describes no code. `okf-scaffold.sh --profile wiki`
  lays down `reference/`, `playbooks/` and `decisions/` with non-code formats and writes
  `.okf-profile` (`wiki`) beside the bundle. With no `drift.lock`, the gate reports step 6
  as not applicable instead of warning, and no longer reports a missing `project/state.md`
  or empty `code_refs`; recall runs without the drift join and labels each hit
  `not drift-tracked (wiki)`. A wiki with a `drift.lock` gets the drift check back for what it
  bound, in the gate and in recall. An unknown profile fails closed (exit 2) in both gate and recall.
  The scaffold refuses, before writing anything, to lay down a bundle whose profile
  disagrees with an existing `.okf-profile`, or a wiki into a repository that shows code
  signs (`drift.lock`, `.okf-drift-version`, `knowledge/project/state.md`).
  Measured on the reference wiki consumer (26 concepts): the gate went from three
  warnings that did not apply to none.
- The gate warns on an open question written into a concept, `[TO VERIFY]` or
  `[DA VERIFICARE]`, in both profiles. Template placeholders still FAIL.
- The gate FAILS on a bundle with no concept, which every per-concept check passes
  vacuously. A fresh wiki scaffold fails it, as a fresh code scaffold already did.
- CI: a wiki scaffold validates clean, the gate fails it empty and passes it populated
  with no warnings, and recall serves it through the real okf.

### Fixed

- The gate's pass line said "no warnings" even after printing warnings; it now counts
  them, including the ones printed before the Perl stage. With a `drift.lock` present and
  no `drift` on PATH it says "step 6 did not run" instead of "skipped (no drift.lock)".

## [0.10.0] - 2026-09-27

### Added

- `project/state-evidence.md` is scaffolded next to `project/state.md`: one entry per state
  line, same headings, same order, holding what was observed, where, when and what is
  still owed. It is read by item, never whole, and the gate exempts it from the coverage
  and discoverability warnings exactly like the snapshot. Measured on the reference
  consumer: with nowhere to put per-item evidence, its snapshot grew to 58 KB (~15k
  tokens, read at the start of every session, the longest item 2,744 characters) while
  keeping the three lists. Split into a one-line snapshot and an evidence file, the same
  items came to 7.7 KB, the longest 201.
- The gate warns on a `state.md` item longer than 300 characters. Against the reference
  consumer's pre-split snapshot it reports 38; against the split one, none.

### Changed

- `state.md`'s rule is one line per item ending with a bracket saying how far the claim
  reaches (the project's own ladder, e.g. `[code]`, `[CI]`, `[prod]`). The fixed counts
  (Working 3-7, the others 0-7) are gone. The reference consumer holds 34 working items
  in 7.7 KB and reads fine, so the budget is the line, not the count.
- `Work Loop`: **Context** also reads `main`'s changes to `state.md` since the merge-base
  when the branch is behind `origin/main`, because a branch's snapshot is only as new as
  its merge-base. On the reference consumer a stale worktree snapshot once led to
  re-implementing a PR already merged. It opens `state-evidence.md` only for the items
  the task touches. **Grow** updates both the line and its evidence entry. The template
  `Navigation` says the same, for new consumers only (an existing one is kept
  byte-for-byte).
- `okf-write`, `okf-setup`, `okf-migrate` and the population and resync prompts follow
  the new rule.

### Fixed

- Integration recognises the outgoing v0.9.2 `Work Loop` body digest (`460a6d6b3a95…`),
  so a 0.9.2 consumer's CLAUDE section is upgraded in place rather than refused as
  customized.

## [0.9.2] - 2026-09-23

### Changed

- `okf-runtime` now says when to run the gate: once as a baseline, once before pushing,
  and after a FAIL only once every named finding is fixed — with
  `drift check --changed <path>` for the mid-work question about one path. The skill said
  how to run the gate and never when, and the reference consumer's heaviest sessions ran
  it 57–60 times each, 13–17 of them FAILs re-run after fixing a single finding.
- The local gate moves from "before committing" to "before pushing", in the `Work Loop`
  template and in `okf-write`. CI already runs the same gate on every PR and only the
  branch head merges, so a per-commit run bought nothing the pre-push run does not.

### Fixed

- Integration recognises the outgoing v0.9.0–v0.9.1 `Work Loop` body digest
  (`e9a9556dff30…`), added before the template changed, so an official 0.9.x consumer's
  CLAUDE section is upgraded in place rather than refused as customized.
- The scaffolded `decisions/index.md` no longer spells its superseded-decision example as
  link syntax. okf v0.4.2 parses links inside inline code and reports the placeholder
  `/decisions/<new-slug>.md` as a broken link, which the gate treats as fatal; okf v0.3.0
  did not. The sentence now names the path without the `[title](…)` form.

## [0.9.1] - 2026-09-19

### Fixed

- The drift version check reads the pin from `.github/workflows/knowledge.yml` **or** from
  that same file renamed `.yaml`. 0.9.0 made a `drift --version` disagreeing with the
  workflow's pin fatal on an adopted repository, but read it from one hardcoded name, so a
  consumer whose every other workflow carries `.yaml` — and which therefore renamed this
  one — had the whole comparison skipped in silence: the gate stayed green with the local
  and CI detectors disagreeing, which is the exact failure the check was added to catch.
  Measured on the reference consumer, whose 17 workflows are all `.yaml`. The FAIL message
  now names the file that was actually read. Sabotage-verified: against 0.9.0's script the
  `.yaml` case passes the gate.
- Integration writes the gate workflow to the name the consumer already uses. With the
  template's `.yml` hardcoded as the write target, a repository carrying `knowledge.yaml`
  got a SECOND gate workflow installed beside the first, both running on every PR.
  `knowledge.yaml` is now upgraded in place when no `knowledge.yml` is present; a
  customized one is refused for an explicit merge exactly as before.

## [0.9.0] - 2026-09-19

### Fixed

- Integration recognises the outgoing v0.8.0–v0.8.2 `Work Loop` body digest
  (`dfacead5b7d2…`). A consumer's CLAUDE section is accepted when its body equals the
  current template verbatim **or** its digest is listed, so without this entry the
  template change below would refuse every official 0.8.2 consumer as "customized; merge
  explicitly". The `SECTIONS` comments now name the release range each digest covers, and
  a launcher case upgrades an official v0.8.2 `CLAUDE.md` with the current template.
- The integration helper no longer parses concept frontmatter with a strict YAML parser.
  okf accepts a `description:` whose value starts with an unquoted backtick — 12 concepts
  on the reference consumer carry one — and PyYAML raises `while scanning for the next
  token` on it, so `check_bindings` aborted with exit 2 before any CLAUDE.md logic and a
  bundle that passes the gate could not be integrated at all. The helper needs only
  `code_refs`, and now reads it with the same line rule the bootstrap and the gate use.
  Pre-existing since 0.7.0. The script no longer imports PyYAML, so the `uvx --with
  pyyaml` prefix is gone from every invocation in the README and `/okf-setup`.
- The gate's and recall's re-stamp target is the anchor's `identity`, not its `path`.
  drift's JSON carries the two separately and `drift link` takes the identity, so for a
  stale **symbol** anchor the printed repair used to create a second, whole-file binding
  and leave the symbol one exactly as stale as it was. Both are now shell-quoted with
  single quotes (a doc path can hold a space; an identity always holds a `#`), and the
  gate's "drifted from" line names the identity too.
- Blame is labelled as what it is. drift computes it with `git log -1 -- <file>`, so the
  commit it names is the **last commit to touch the file**, not necessarily the one that
  moved the ground under the concept — and once a file has drifted, any later unrelated
  commit to it takes that place and the real cause stops being mentioned anywhere. The
  gate and recall now print `last commit touching this file (not necessarily the cause):
  …`; `/okf-read` says to read the working tree and staged changes first and treat the
  commit as a lead; `okf-quirks.md` records both consequences. Recall's missing-subject
  fallback is aligned on the wording the gate and the skill already used,
  `(uncommitted change — nothing to blame yet)`.

### Added

- The Verify Checklist template carries a fixed first item: the knowledge gate ran with
  drift and is green, at the START of the work as a baseline and again at the end. A code
  change can stale a concept without touching `knowledge/`, so that directory is never
  "out of scope" for the gate. Measured: the gate's template-residue step still rejects
  the annotation beneath it and accepts the item.
- The CLAUDE template's Context step gains an impact check — `drift check --changed
  <path> --format json` for every path the task plans to touch, reported as candidates
  that may alarm together with every planned path no concept covers — and a baseline gate
  run whose output is kept, so an alarm already present is inherited rather than blamed on
  the change. Verify names the gate as the checklist's first item.
- `/okf-write` Step 2 gains "Where the anchor goes": anchor the claim's whole dependency
  set rather than the deepest call — the entry point when routing or defaults live there,
  every implementation the prose cites in every language, a whole file for an unsupported
  language — and a claim of absence, exclusivity or count is watched by no anchor at all,
  so it is removed, written as a dated measurement, or proved by a lane the concept names.
  `okf-quirks.md` gains the wrapper-with-policy consequence behind it.
- `/okf-read` and the CLAUDE template say when recall beats grep: recall answers what is
  WRITTEN about an area and what was observed about it; Grep and LSP find code.
- Recall gives every surviving hit **three independent signals** in place of the single
  word `fresh`: `N target(s) unchanged` or `no tracked target` (from drift's per-doc
  `anchors[]`), the concept's own `status` or `no status`, and `review current` /
  `review expired <date>` / `no review date` from `stale_after` against today. A paragraph
  after the hit list says what they do and do not mean, the header no longer says "fresh",
  and `/okf-read` carries the contract: no word in the output may be read as "verified" —
  `targets unchanged` is an observation about the anchors, not a statement about the prose,
  and it says nothing about claims the anchors do not cover. Measured on okf v0.3.0:
  `okf search --json` does **not** emit `status` even for a concept whose frontmatter
  carries it, so recall reads it from the file, by the same read that already yielded
  `last_updated`. The WITHHELD block still wins: a stale concept never reaches the hit
  list, deprecated or not.
- `OKF_REQUIRE_TRACKING=<glob>[,<glob>...]` makes the coverage warning FATAL for the
  concepts it matches — shell globs over the concept path relative to the bundle, `*`
  stopping at a `/` and `**` crossing one, and the failure names the glob. Unset, the
  default, leaves coverage a warning. Documented in `/okf-runtime` and the README.
- A green gate must mean the detector ran. On a repository that has **adopted** drift —
  `.okf-drift-version` and `drift.lock` both present at the bundle's parent — a missing
  `drift` binary is now a FAIL, and so is a `drift --version` that disagrees with the
  version pinned in `.github/workflows/knowledge.yml`. A repository that never adopted
  drift keeps exactly today's warning. Without this a worker without drift gets two green
  local runs and a red CI.
- `/okf-write` Step 0's table gains the superseded row — `status: deprecated`, a
  `Superseded by` link, and the successor written — a rule that existed only inside the
  decision-format paragraph.
- Plugin CI drives one scratch repo through the whole loop with the **real** pinned okf
  and drift: the three signals, a deprecated concept with an expired review date, a moved
  symbol anchor withheld, the gate's printed re-stamp command executed, and the lock
  holding exactly one binding for that doc afterwards. The stubbed selftests cannot prove
  parser compatibility; this step can.

### Changed

- Non-code paths take no *automatic* binding, but a hand `drift link` on one is a
  **deliberate** content anchor and stays valid: when a claim's truth lives in a workflow
  trigger, a Kconfig value or a fixture's shape, hand-link it and accept that a reformat
  will alarm, or restate the claim as a dated observation. The bootstrap now prints
  `held-non-code <doc> -> <target> (deliberate content anchor — kept)` with no `drift
  unlink` command beside it; that hint moved to its header comment. Setup, write, migrate,
  the CLAUDE template, the populate prompt, quirks and the README carry the same sentence.
- The resync prompt re-reads by hand every concept the gate reports with no tracked
  target: nothing checked it, and `git log -- <its code_refs>` is vacuous on empty
  `code_refs`, so neither existing check ever flags it.
- The README's integration notes record the one manual upgrade step: integration never
  writes `knowledge/project/conventions.md`, so an existing consumer adds the checklist
  item itself.
- The gate's 29 identical `code_refs is empty` warnings become **two grouped lines from
  two sources**, because they were two questions and one of them was answering for both:
  `N concept(s) with no tracked target (no drift anchor; nothing checks them)` computed
  from drift's report, and `N concept(s) with empty code_refs (okf search --for-path
  cannot find them)` computed from `code_refs` as before. A concept with non-code
  `code_refs` and no anchor is coverage-warned and not discoverability-warned; a concept
  with a hand anchor and empty `code_refs` is the reverse; both were misreported.
  `project/state.md` stays exempt from both, and when drift did not run nothing is said
  about coverage at all.

### Known gaps

- **Coverage is a warning by default.** A concept that nothing checks does not fail the
  gate unless a consumer opts in with `OKF_REQUIRE_TRACKING`. Making it fatal by default
  would fail every bundle that has not finished binding — 29 concepts on the bundle this
  release was measured against. Coverage is also computed from step 6's report, so neither
  the warning nor the opt-in fatal can fire on a repository where drift did not run.
- **Blame is `git log -1 -- <file>`, and this release only labels it.** It still names the
  last commit to touch the file rather than the commit that moved the anchored
  declaration; an unrelated later commit to the same file displaces the real cause
  entirely. Finding the causing commit is drift's to fix, and is filed there.
- **Removing a binding from `drift.lock` is only sometimes visible.** Nothing compares the
  lock against what a concept claims to be watching, so deleting a `[[bindings]]` entry by
  hand is not reported as a removal. The acceptance comparison on 2026-09-19 measured what
  this release does catch: when the deleted entry was the concept's LAST binding, the
  coverage warning names it (29 → 30 untracked concepts on the reference consumer), and
  `OKF_REQUIRE_TRACKING` makes that fatal. What stays silent is a concept that keeps at
  least one other binding — three anchors down to one loses coverage with every check
  green — and any repository where drift did not run, since coverage is computed from the
  drift report. The gate still notices only the opposite direction on its own: a binding
  whose DOC no longer exists.

## [0.8.2] - 2026-09-17

### Fixed

- The drift bootstrap now treats a code path as already bound when the same concept holds
  either the whole file or a `path#Symbol` binding, so reruns do not add duplicate
  whole-file bindings after symbol-level narrowing.
- `#Symbol` entries in `code_refs` now fail fast with guidance to list the file in
  `code_refs` and put the symbol anchor in `drift.lock` via `drift link`.
- Runtime selftests cover both bootstrap regressions and sabotage-verify each fix.

## [0.8.1] - 2026-09-17

### Fixed

- The gate now distinguishes drift findings from execution errors: stale or broken
  markdown outside the knowledge bundle is reported as a note and does not fail the gate
  when every bundle concept is fresh, while a non-zero report with no findings remains
  fatal. Runtime selftests cover both paths and are sabotage-verified.

## [0.8.0] - 2026-09-17

### Added

- The drift bootstrap now binds only code `code_refs` paths from a fixed extension list;
  every governed path remains under okf's existence check. It reports `not-code` paths and
  existing non-code bindings as `held-non-code` with the exact manual `drift unlink` command.
- Offline runtime regression coverage exercises the code-only filter, all-non-code directory
  expansion, held non-code bindings, and the gate's acceptance of unbound paths.

### Changed

- Setup, migration, writing, reading, templates, quirks, the README and runtime headers now
  distinguish automatic code-content drift bindings from okf's existence-only checks for
  non-code paths. Integration accepts the official v0.7.0 Work Loop digest while updating it.

### Known gaps

- A data file whose content a concept describes needs a hand `drift link`; the bootstrap does
  not provide an environment override for its fixed code-extension list.
- Existing non-code bindings are reported, not removed; remove them explicitly with the
  printed `drift unlink` command.

## [0.7.0] - 2026-09-16

### Added

- Wrapper-free consumer integration: the model-invocable `okf-runtime` skill resolves
  its plugin launcher from the host-supplied skill directory for pinned gate/recall.
  The four existing skills remain manual-triggered. No cache-version paths or implicit
  plugin-root environment are stored in consumer instructions.
- Standalone consumer CI bootstrap verifies the pinned launcher before execution,
  requires **v0.7.0** or a later compatible release, and disables the development
  override. Consumer adoption uses the release's published SHA256SUMS asset.
- Plugin-only integration helper with all-candidate preflight, exact generated wrapper
  recognition and official historical shim/workflow hashes independent of the current
  pin. It preserves project navigation, refuses customized/symlinked/bound deletion
  candidates, reports historical operational references, and leaves every bundle/lock
  byte untouched. Reapplication is idempotent.
- Offline fixture-release contracts exercise launcher roots, pin validation, cache
  corruption/concurrent worktrees, the actual CI template without a plugin, skill
  resolution, and safe integration conversion. The existing runtime suite also runs
  through the pinned launcher.

### Changed

- The sole `okf-shim.sh` accepts `--repo-root`, retains legacy positional invocation,
  falls back to the cwd's Git root, and always executes at the selected consumer root.
  Development bypasses are explicit in diagnostics; normal launches still verify cold
  downloads and warm caches. Root-aware use diagnoses old incompatible pins.
- Pin generation validates unique well-formed hashes for all required runtime entries
  including the launcher and stages the file before replacement. Release checksum
  validation checks all four required entries. Gate/recall algorithms are unchanged.
- Setup, mex migration, writing/reading, templates and next-step diagnostics now point
  to the plugin runtime or standalone verified bootstrap, not consumer wrappers.

### Known gaps

- Integration apply uses atomic per-file replacement, not a multi-file transaction;
  avoid concurrent consumer edits and review/retry after filesystem failures. Unknown
  or customized integrations require an explicit human merge.
- SHA-256 pins cover plugin scripts, not the separate drift installer. The development
  override deliberately bypasses verification; gate degradation without adopted drift
  and recall's refusal without drift remain unchanged.

## [0.6.2] - 2026-09-16

### Fixed

- An installed, adopted drift checker that emits no JSON now fails the gate instead of
  reporting success with step 6 skipped. Nonzero validator/checker statuses cannot become
  a clean gate even when stdout contains a fresh-looking report; structured stale findings
  remain visible. Missing per-document verdicts and partial reports that omit a concept
  are no longer assumed fresh.
- Recall normalizes relative, dotted and absolute bundle paths into drift's repository-root
  namespace. Missing or unknown verdicts fail closed before any search result is printed,
  rather than promoting stale or unchecked concepts to fresh.
- Failed searches and malformed search/check reports no longer look like a successful empty
  search. Recall preserves dependency diagnostics and distinguishes drift's exit-1 findings
  from execution errors.
- Recall, like the gate, passes JSON to Perl through private temporary files, not command
  arguments. Large search and drift reports no longer hit Linux's per-argument size limit;
  temporary files are removed on success, failure and handled termination.

### Added

- Offline runtime regression tests exercise process failures, malformed and missing verdicts,
  equivalent bundle paths, valid empty searches, and reports larger than 131 KB. CI runs them
  alongside the existing checksum selftest and gate size/path regressions.

### Known gaps

- The gate still warns when drift is not installed or no lock exists, for repositories that
  have not adopted it. CI consumers must retain their explicit dependency/version preflight.
- Digest verification protects the fetched plugin scripts, not the separate mutable drift
  installer; `OKF_DRIFT_ROOT` remains an intentional local-development bypass.

## [0.6.1] - 2026-09-16

Two defects, both found on the first CI run after a consumer repo adopted the gate, and
both invisible on a developer machine. Neither could have been caught by anything ci.yml
ran before this release, so each now has a regression test.

1. **The gate died on Linux once the bundle grew.** `okf-check.sh` collected
   `okf validate --json` and `drift check --format json` into shell variables and passed
   both to perl as ARGUMENTS. Linux caps a single argument at `MAX_ARG_STRLEN` — 131072
   bytes, 32 pages — independently of `ARG_MAX`. Measured on a 27-document, 48-anchor
   bundle: `drift check` emitted 183806 bytes, 1.4x the cap, and `execve` refused with
   `E2BIG`. The gate died as `okf-check.sh: 60: exec: perl: Argument list too long`, exit
   126. macOS has no comparable per-argument cap, so the gate was green on every developer
   machine and red on the first CI run. Bisected in an alpine container: 131071 bytes pass,
   131072 fail.
2. **An absolute bundle path silently skipped step 6.** `drift check` runs from the
   bundle's parent and reports paths relative to it. Step 6 filtered those against
   `$bundle`, which holds only while `$bundle` is a plain relative name from the repo root.
   Given `/abs/path/knowledge`, or `../knowledge` from a subdirectory, no drift path could
   match: every doc was skipped and the gate printed `0 doc(s) / 0 drift anchor(s) fresh`
   and exited 0 over a bundle whose concepts were genuinely stale. Measured with two
   concepts drifted: `okf-check.sh knowledge` reported 2 FAIL and exit 1, while
   `okf-check.sh /abs/path/knowledge` reported ok and exit 0. Steps 1 to 5 were unaffected
   throughout — frontmatter, indexes and template residue were still checked — so this was
   never "the gate checks nothing"; it was the gate silently dropping the one step it
   exists for.

### Fixed

- **Both JSON blobs reach perl through files.** They are written into an `mktemp -d`
  directory and perl receives the PATHS. `exec` is dropped so the EXIT trap survives to
  remove the directory; perl's status is forwarded by hand instead. Perl reads them with an
  explicit `:raw` slurp rather than the existing `:utf8` one, because `decode_json` expects
  UTF-8 octets and a `:utf8` read would hand it characters.
- **Step 6 matches `basename($bundle)`,** the bundle's name within the parent drift runs
  from, at both comparison sites: the doc filter and the anchor count. Fixing only the
  first made the absolute form report `27 doc(s)` with `0 anchors`, which is how the second
  site was found.

### Added

- **A gate that checked nothing can no longer report freshness.** When drift returns JSON
  and the bundle has concepts but not one doc matched, that is now a FAIL naming both
  sides, instead of a pass. Defence in depth for a failure that was silent rather than
  loud.
- **A regression test per defect in `ci.yml`.** A stub drift emitting 296176 bytes, and a
  stub reporting only docs outside the bundle. The second doubles as the positive control
  for the guard above: without a case where zero docs match, the guard could ship inert.
  Both were sabotage-verified in an alpine container — each fails against 0.6.0 and passes
  against 0.6.1 — and both were extracted from the YAML and executed before release,
  because a CI step that has never run is not a test.


## [0.6.0] - 2026-09-16

Three defects in the 0.5.x shim, all measured on a consumer repo with five worktrees on
2026-09-16. Each of them could leave a gate green that had checked nothing.

1. **A truncated download was accepted.** The only validation was "the first line starts
   with `#!`". Two lines of a 221-line `okf-check.sh` passed it, were cached, and the gate
   then exited 0 having checked nothing — silently green, and cached forever, because the
   cache key is the tag.
2. **The download went to a fixed `$cached.part`.** Five worktrees of the same repo running
   their first gate at once wrote one another's file, which could leave a damaged script
   that passed (1) and was then cached under the tag for good.
3. **A git tag is not fixed content.** A moved tag changes what is fetched while
   `.okf-drift-version` says the same thing. Nothing pinned the bytes.

### Changed

- **`.okf-drift-version` is a lockfile, not a tag.** Line 1 is still the tag; every other
  line is `<sha256>  <name>` in `sha256sum` output format, so `shasum -c` reads it. The
  filename is unchanged — consumer repos already carry it, and the shim tells a 0.5.x
  one-line file apart by finding no pin line for the script it was asked for.
- **`scripts/okf-shim.sh` pins by content.** It downloads to a unique `mktemp` file next to
  the cache (fixing 2), computes sha256 with `shasum -a 256` or `sha256sum`, and moves it
  into the cache only on a match (fixing 1 and 3). It then re-hashes the **cached** file on
  every later run: a cache damaged after the fact is an error, not a green gate. Every
  failure — a 404, an empty body, a digest mismatch on download or in cache, a missing or
  empty lockfile, a lockfile with no pin line for the requested script, or neither hashing
  tool on `PATH` — exits 2 with one line naming expected vs found.
  `$OKF_DRIFT_ROOT` still wins over the pin and is **exempt** from the hash check by
  design: the file being edited cannot match a published digest. The file says so.
- `.github/workflows/release.yml` computes `SHA256SUMS` over `scripts/*.sh` and
  `scripts/*.py` at the tag, asserts it is non-empty and mentions `okf-check.sh`, and
  attaches it to the GitHub Release.
- `/okf-setup` Step 3 and `/okf-migrate` Step 4 write the consumer lockfile **from that
  asset** and say never to write it by hand, with the exact `okf-pin.sh` and
  `gh release download` commands. `knowledge.yml`'s header says the fetched gate is
  digest-checked, and that a warm cache is re-verified rather than trusted.

### Added

- `scripts/okf-pin.sh <tag> [repo-root]` — writes a consumer repo's `.okf-drift-version`
  from that release's `SHA256SUMS` (via `gh`, falling back to the asset's URL). Refuses an
  empty asset or one with no `okf-check.sh` line.
- `scripts/okf-shim-selftest.sh [tag]` — the regression test, run by `ci.yml` against a
  real tag. Four properties, of which (a) and (b) fail against the 0.5.1 shim: a truncated
  cached script is rejected with exit 2 and the gate does not run; a cached script with one
  byte changed is rejected; a lockfile disagreeing with the tag's real content is rejected
  on download and nothing is cached; and the happy path still fetches, verifies, caches and
  runs the gate. It also checks that a lockfile with no pin line for the script is an error.
- `ci.yml` additionally proves `okf-pin.sh` writes a lockfile the shim accepts, against the
  newest release that carries the asset.

## [0.5.1] - 2026-09-16

### Changed

- Docs only: the two repositories the plugin was measured on are now called repo A (a Rust/Python/Swift protocol family) and repo B (a TypeScript monorepo); their names, one plan path and a few file paths and symbol names are gone from the skills, the quirks file, the templates and one script comment. Every measured number is unchanged. Scripts are byte-identical to 0.5.0 apart from that comment.

## [0.5.0] - 2026-09-16

### Changed

- **A consumer repository no longer vendors the scripts.** `/okf-setup` and `/okf-migrate`
  now install `scripts/okf-shim.sh` plus a `.okf-drift-version` holding a single tag, and
  write `scripts/okf-check.sh` and `scripts/okf-recall.sh` as two-line wrappers that
  `exec` the shim. A vendored copy drifts from the plugin silently and nothing in either
  repository can see that it has; a pinned one moves only when `.okf-drift-version` does,
  and the move is a one-line diff a reviewer can read.
- `skills/okf-setup/templates/knowledge.yml` says that the gate now needs network access
  on its first run in a job. The command CI runs is unchanged — `scripts/okf-check.sh
  knowledge` — and `curl` was already used by the step above it to install drift.

### Added

- `scripts/okf-shim.sh` — resolves a script in this order: `$OKF_DRIFT_ROOT/scripts/<name>`
  when that variable points at a local plugin checkout (so the plugin can be developed
  against a real repo without republishing), otherwise
  `${XDG_CACHE_HOME:-$HOME/.cache}/okf-drift/<tag>/<name>`, populated on first use from
  `raw.githubusercontent.com/alvistar/okf-drift/<tag>/scripts/<name>`. A download that
  404s, arrives empty, or does not start with `#!` is fatal: running nothing must never
  look like a clean gate.

## [0.4.0] - 2026-09-16

First release as a standalone repository. The history below was split out of a private
monorepo with `git subtree split`, so every commit under `0.4.0` predates this tag.

### Added

- `/okf-setup` — scaffolds a fixed OKF v0.2 bundle (`project/{state,stack,setup,conventions}`,
  `architecture/`, one concept per decision, one per playbook) that passes
  `okf validate --strict` before a word is written, plus the population and resync prompts
  and the `CLAUDE.md` Knowledge Bundle / Work Loop / Navigation sections.
- `scripts/okf-check.sh` — the six-step gate for what `okf validate` was measured *not* to
  check: its own warnings treated as failures, index rows resolved both ways with the
  concept's description verbatim, ISO `last_updated`/`stale_after`, decision
  `date`/`status`/supersession, no template residue, no empty sections, the reserved files,
  and the drift join. 21 mutations verified.
- The drift phase. `scripts/okf-drift-bootstrap.sh` writes one `drift link` per `code_refs`
  entry into a repo-root `drift.lock`; `scripts/okf-recall.sh` joins `okf search --json`
  with `drift check --format json` and **withholds** a concept whose bound code moved after
  it was written, with the commit to blame; gate step 6 fails on the same condition but only
  *warns* when there is no lock, so the gate keeps working in a repo that has not adopted
  drift. Recall refuses, the gate degrades — a skipped gate step is visible in the gate's
  own output, a missing check inside a recall is visible nowhere.
- `/okf-write` — the record half, with the rule that makes the alarm worth anything: the
  agent may re-stamp a binding with `drift link … --doc-is-still-accurate`, and may never do
  it silently. Every re-stamp is paired with a dated line in `knowledge/log.md`.
- `/okf-read` — recall through `okf-recall.sh`, and how to read a WITHHELD block (it is a
  refusal, not a weaker hit).
- `/okf-migrate` and `scripts/okf-migrate.py` — a mex scaffold (`.mex/`: ROUTER, context/,
  patterns/, `grounds_to`, `mex://` anchors) converted into this layout without losing a
  document or a grounding. Node ids are resolved through `mex graph get` while the graph
  still exists; frontmatter is written by hand, one line per key, because a YAML dumper's
  fold silently truncated 22 descriptions on the first migration.
- `skills/okf-setup/templates/knowledge.yml` — the gate as a blocking CI job, on every PR
  and on push to `main`. The PR that makes a concept stale is almost always one that touches
  only code, and nobody in that PR has a reason to run the gate. `fetch-depth: 0` because
  drift's blame reads `git log`; `okf version && drift --version` before the gate, because
  a failed install would otherwise leave the job green with step 6 silently skipped.
- `skills/okf-setup/references/okf-quirks.md` — everything measured on okf v0.3.0, drift
  v0.10.1 and mex 0.8.2 on 2026-09-16, including the three `drift link` refusals, the
  `#Symbol` anchor forms each language accepts, and the one fact the whole design rests on:
  editing a doc does **not** clear its staleness.

[Unreleased]: https://github.com/alvistar/okf-drift/compare/v0.9.2...HEAD
[0.10.0]: https://github.com/alvistar/okf-drift/compare/v0.9.2...v0.10.0
[0.9.2]: https://github.com/alvistar/okf-drift/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/alvistar/okf-drift/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/alvistar/okf-drift/compare/v0.8.2...v0.9.0
[0.8.2]: https://github.com/alvistar/okf-drift/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/alvistar/okf-drift/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/alvistar/okf-drift/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/alvistar/okf-drift/compare/v0.6.2...v0.7.0
[0.6.2]: https://github.com/alvistar/okf-drift/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/alvistar/okf-drift/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/alvistar/okf-drift/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/alvistar/okf-drift/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/alvistar/okf-drift/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/alvistar/okf-drift/releases/tag/v0.4.0
