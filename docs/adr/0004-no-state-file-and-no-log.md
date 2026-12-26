# No state file and no log by default

Status: accepted, 2026-12-26 (owner). Supersedes ADR 0001.

The scaffold laid down `project/state.md` (what works, what is not built, what is broken), `project/state-evidence.md` (the dates and measurements behind each line) and a log entry per branch. OKF asks for none of them: it reserves the names `index.md` and `log.md` and requires neither. Each one restated a fact that has a home elsewhere, so each one went stale or conflicted. The bundle now holds only what the code, the issue tracker and git do not say, and the plugin creates neither a state file nor a log.

Measured on one consumer on 2026-12-26, over the month since its bundle was created:

- The two state files were the most edited files of the bundle, with 209 and 225 of the repository's 509 non-merge commits, and about 70 merges had to combine both sides of each.
- 92 of the 94 items of `state.md` said what works. `state-evidence.md` had reached 140 KB, and the two were 44 % of the bundle text the sessions that write code loaded.
- `state.md` said "Known issues: None known" while the tracker held at least four open bugs, and some work still owed was recorded only there, where nobody who reads the issues finds it.
- 40 of 88 decisions met the gate's "link to a concept outside `decisions/`" rule with a link to a state file and nothing else.
- A log line mostly repeated its commit and its PR. About 5 % of the sessions opened a log entry without also writing one.

## Where each fact lives

| Fact | Home |
|---|---|
| What works | the code, its tests and the specification |
| What is missing, owed or known broken | an issue |
| Why a choice was made, and the measurement that settled it | the decision, with the date |
| The story of a change, a read-repair included | the commit and the PR |

A repository with no curated issue tracker may keep a `project/state.md`: what is missing, what is owed and the known issues, never what works. The gate warns when it passes 100 lines. Without the limit the file becomes an inventory again: 0.10.0 had bounded the length of a line and not the number of lines.

## Considered Options

- **Keep both state files and correct them**: the cost, the conflicts and the hidden owed work stay.
- **A minimal state file everywhere**: where the issues are kept, it is a copy of them.
- **Keep the log entries**: they never conflict, which ADR 0001 achieved, but the text still repeats the PR.
- **Use `okf` alone**: of nine defects put one at a time in a copy of the consumer's bundle, okf v0.9.2 fails two, warns on two and does not see five; the gate failed all nine.

## Consequences

- The gate asks for neither file. It no longer judges a log: a `log.md` and a `log/` from before are an archive, frozen or not, and nothing writes them. `okf-log.sh` is gone; a consumer pinned to an older release still runs that release's copy.
- The gate no longer asks a decision to link outside `decisions/`. okf's orphan check still asks every concept for one link, in or out.
- `/okf-migrate` Part 6 moves a bundle off the state files: owed work goes to issues and measurements to decisions, with the owner's consent, before anything is deleted.
- With no evidence file, a measurement survives only if it is written in the decision it settles. `/okf-write` says so.
