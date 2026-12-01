# How shared files work

Every package keeps its own full copy of each shared file: the rules an
assistant or reviewer follows are always readable in the repository, at the
commit being reviewed. The plugin holds the canonical copy and a check that
compares the two. Nothing in a package points outside it.

The list of shared files is
[canonical.json](../assets/scripts/canonical.json); the canonical files are in
`plugin/assets/package/`; the check is
[sync_check.py](../assets/scripts/sync_check.py).

## Four ways a file is shared

- **exact**: the whole file is the same in every package, once the package's
  values are filled in (its name, default branch, and the values in its
  profile).
- **block**: only a marked section is shared, using the markers the packages
  already have. AGENTS.md shares the section between
  `<!-- Shared development conventions: ...` and
  `<!-- End of shared development conventions. -->`; REVIEWING.md shares the
  one between `<!-- Shared review core: ...` and
  `<!-- End of the shared review core. -->`.
- **lines**: each listed line must be present in `.Rbuildignore` or
  `.gitignore`; other lines are the package's own.
- **template**: created once for a new package, then the package's own
  (`PACKAGE_REVIEW.md`, the live-test helper).

Some files apply only to some packages: Air's files only where the profile
says `"formatter": "air"`, `.claude/` only where `"assistant_files": "yes"`.

## The profile

Each package has `.github/r-package-workflow.json`:

```json
{
  "release": "0.2.0",
  "values": {
    "formatter": "air",
    "live_env": "CDC_LOCATOR_LIVE_TESTS",
    "air_suggest_level": "error",
    "ci_note": "# Offline tests only: CDC_LOCATOR_LIVE_TESTS is not set here, ..."
  },
  "adopted": {"PR_REVIEW.md": "<sha256>", "...": "..."},
  "exceptions": [
    {"path": ".github/workflows/pr-commands.yaml",
     "reason": "adds /render for the README and pipeline diagram",
     "decision": "https://github.com/VagishHemmige/CDCAtlas/pull/...",
     "package_hash": "<written by --record>", "plugin_hash": "<written by --record>"}
  ]
}
```

- **values** fill the parts of shared files that differ by package. Every
  value and its default is listed in canonical.json; the defaults suit a new
  package.
- **release** and **adopted** record which plugin release the package last
  took, with a hash of the plugin's text for each shared file or section at
  that release. `sync_check.py PACKAGE --record PATH` writes them for every
  file currently in sync. The release itself is recorded only when every
  shared file is in sync or a current exception (a file still behind counts
  as outstanding); until then the profile keeps the last completed release
  and lists the new one as partly adopted.
- **exceptions** are local differences the maintainer has accepted, each with
  its reason and where it was decided. `--record` pins each new exception to
  the two texts it approves; if the package's copy or the plugin's changes
  afterwards, the check reports "exception outdated" until the maintainer
  reviews it again and renews it with `--record PROFILE --renew FILE`. An
  ordinary `--record` never renews one. For `.Rbuildignore` and `.gitignore`,
  an exception lists its `declined_lines` instead, and `--create` leaves
  those lines out. Keep one exception entry per file: the check refuses a
  profile with two.

Until a package adopts the plugin, its draft profile is in this repository's
`packages/` folder; `--profile packages/NAME.json` uses it.

## What the check reports

For each shared file or section, comparing the package's text, the plugin's
text, and the hash the package recorded when it adopted:

| Status | Meaning | What to do |
|---|---|---|
| in sync | Same as the plugin | Nothing |
| behind | Unchanged since adoption; the plugin has moved on | Bring the plugin's version in |
| ahead | Changed in the package; the plugin hasn't moved | Carry it to the plugin, or record an exception |
| conflict | Both changed since adoption | Settle by hand with the maintainer |
| differs (not adopted) | No adoption record | Read the file's history in both repositories to tell which way |
| exception | A recorded local difference, unchanged since it was approved | Nothing, unless the reason no longer holds |
| exception outdated, exception (not pinned) | One side changed since the exception was approved, or it was never pinned | Review it again, then `--record` |
| not used (new packages only) | A template the package doesn't use (it has its own live-test guard) | Nothing |
| missing, missing lines, no shared section | Not there | Add it |

`--strict` exits with an error for anything but in sync, behind, a current
exception and templates, for use in a package's CI once it has adopted. With
`--github` too, it also fails when the ruleset can't be read: unknown is not
a pass. The statuses the gate "sets" are read from its script; whether they
actually appear on a PR is checked on a real PR, not here. `--github` adds a read-only comparison of the review statuses the
gate emits with those the default branch's ruleset requires.

## How a change travels

The packages already agreed the process (usRds #143): a change can start in
any repository, and is raised as an issue in the other three. The plugin
adds one step in the middle and records the result:

1. **Start anywhere.** Try the change in one package, in a PR there.
2. **Carry it to the plugin.** A PR in this repository changes the canonical
   file, records the reason in [conventions.md](conventions.md), and bumps the
   release in canonical.json and the four manifests.
3. **Sync each package.** One PR per package brings the new release in and
   updates its profile's `release` and `adopted` hashes. Link the port issues
   so their discussion isn't restarted.

A change to a canonical file changes every package; don't carry one across
on one package's evidence alone without the maintainer seeing it.
