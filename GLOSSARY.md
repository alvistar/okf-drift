# Glossary

**State file**: an optional `project/state.md` in a repository with no curated issue tracker: what is missing, what is owed and the known issues, never what works.
_Avoid_: snapshot, state evidence

**Log archive**: the root `log.md` and the `log/` folders a bundle kept before 0.23.0; nothing writes them and the gate does not judge them.
_Avoid_: frozen log, log entry, legacy log

**Change hint**: the count of commits that touched a concept's governed paths since the concept's last commit, shown next to it in recall. It tells the reader where to look in the code; it obliges nobody to do anything.
_Avoid_: stale, drift, alarm

**Read-repair**: correcting a concept at the moment an agent, while relying on it, finds that the code says otherwise. The code wins; the concept is fixed as an ordinary edit.
_Avoid_: re-stamp, verification

**okf binary**: the `okf` command-line tool from okf-agent-memory that validates and searches a bundle; the gate accepts only the releases of it that were measured.
_Avoid_: okf version (unqualified), okf

**Format version**: the OKF specification release a bundle declares with `okf_version` in its root `index.md`; it says how the bundle's files are read, whatever tool reads them.
_Avoid_: okf version (unqualified), spec version

**Plugin pin**: the okf-drift release a consumer repository records in `.okf-drift-version`, which fixes the gate and recall scripts it runs.
_Avoid_: okf version (unqualified), pinned okf
