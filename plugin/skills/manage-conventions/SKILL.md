---
name: manage-conventions
description: Keep usRds, sRtr, CDCLocator, CDCAtlas and new R packages on one shared, evolving set of conventions - check a package against the plugin's shared files and its own GitHub ruleset, decide whether each difference means the package is behind or has improved on the convention, prepare sync PRs, carry an improvement from one package to the plugin and the others, and set up a new package. Use for "is this package up to date", "what has drifted", "carry this change to the other packages", "adopt the new release", or "start a new package".
---

# Manage the shared conventions

Each package keeps its own full copy of the shared files; the plugin holds
the canonical copy. Read [sharing.md](../../references/sharing.md) first (the four
ways a file is shared, the profile, what each status means, and how a change
travels) and [conventions.md](../../references/conventions.md) (what was decided,
where, and what each package keeps for itself).

*The shared files linked below are in the plugin's `references/` and `assets/`
folders. If a link doesn't open in your app, read the same path in this
release, https://github.com/VagishHemmige/r-package-workflow/tree/v0.2.0/plugin,
or, to run its scripts, `git clone --depth 1 --branch v0.2.0
https://github.com/VagishHemmige/r-package-workflow` and use its `plugin/`.*

Nothing here is pushed, posted, or changed in repository settings without
the maintainer's permission for that action.

## Check a package

In an isolated clone of the package:

```sh
python3 <plugin>/assets/scripts/sync_check.py PATH/TO/PACKAGE --github > report.md
```

`<plugin>` is the installed plugin's folder, two levels above this skill's
`SKILL.md`, or `plugin/` in a clone of the repository.

[sync_check.py](../../assets/scripts/sync_check.py) reads the package's profile
(`.github/r-package-workflow.json`) and compares it with the files listed in
[canonical.json](../../assets/scripts/canonical.json), with the canonical files
in [assets/package/](../../assets/package/). A package that hasn't adopted yet has
a draft profile in the plugin repository's `packages/` folder: pass it with
`--profile`. `--github` reads the default branch's ruleset (read-only, needs
`gh`). Only Python 3 is needed.

Then, for each file that isn't in sync:

- **behind**: propose the plugin's version.
- **ahead**: the package improved it. Propose carrying it to the plugin, or
  recording an exception in the profile if it is only right for this
  package. The maintainer decides which.
- **conflict**, or **differs (not adopted)**: read the file's history in the
  package (`git log -p --follow -- FILE`, with a bounded fetch if the clone
  is shallow) and in the plugin repository, look for the change in the other
  packages, and find the PR or issue that introduced it. Quote that evidence,
  and ask the maintainer when it doesn't settle the direction.
- **no shared section**: the package hasn't ported the section yet; check
  its port issue (sRtr #316, CDCAtlas #201, CDCLocator #31 for the
  development conventions) before proposing anything, so its discussion isn't
  restarted.
- **merge-requirement problems**: give the maintainer the exact ruleset
  change. Never require a status before the gate on the default branch sets
  it.

Report: one line (package, commit, plugin release, adopted release), a table
of each file, its status and the evidence for its direction, the
merge-requirement findings, the package's extra workflows that aren't shared
(so the whole of its CI is visible), and the decisions the maintainer needs
to make, together.

## Prepare a sync PR

One PR per package, "Adopt r-package-workflow X.Y.Z":

1. Bring in each behind or missing file. `sync_check.py PACKAGE --create OUT`
   writes the missing files, and the package's `.Rbuildignore` and
   `.gitignore` with the missing lines added, into OUT; copy from there. It
   never adds a template such as the live-test helper: an existing package
   keeps its own guard. Edit differing files by hand so the package's own
   sections survive.
2. Add or update the profile: values the package needs, any exceptions the
   maintainer accepted (with reason and decision link), then
   `sync_check.py PACKAGE --record PACKAGE/.github/r-package-workflow.json`
   to record the adopted hashes and pin any new exceptions. It records the
   release only when every shared file is in sync or a current exception (a
   file still behind counts as outstanding); otherwise the profile keeps the
   last completed release and lists this one as partly adopted, with what is
   left. It never renews an exception that has gone out of date: after the
   maintainer has reviewed that exception's diff again, add
   `--renew PATH` for it.
3. Under "Decisions for review", list each convention the package takes for
   the first time; conventions.md lists the ones the plugin introduced.
4. Link the relevant port issues. Separate commits for mechanical changes
   (markers, profile) and rule changes.

The PR body carries `<!-- pr-author: ... -->` for the assistant writing it.

## Carry an improvement to the other packages

1. In the plugin repository, change the canonical file in
   `plugin/assets/package/` (or a value's default in canonical.json).
2. Record what changed, why, and where it started in
   `plugin/references/conventions.md`.
3. Bump `release` in canonical.json and the version in the four plugin
   manifests; run `python3 check_links.py` and
   the tests in `.github/scripts/`.
4. After the maintainer merges it, prepare a sync PR in each package.

A canonical change reaches every package, so carry one across only with the
maintainer's agreement, not on one package's evidence alone.

## Set up a new package

1. Ask: name, title and purpose; what data it touches (restricted files the
   user supplies, a public service, or none); its live-test variable and any
   data-location variable; whether it formats with Air; the GitHub owner.
2. Create the skeleton in an isolated directory, in a fresh R session:
   `usethis::create_package()`, `use_mit_license()`, `use_testthat(3)`,
   `use_readme_rmd()`, `use_news_md()`, `use_pkgdown()`. Fill DESCRIPTION,
   with the GitHub URL (the check takes the owner from it).
3. Write the profile's values to `.github/r-package-workflow.json`, then
   `sync_check.py PACKAGE --create PACKAGE --new` to add every shared file,
   the templates, and the required ignore lines. The shared workflows run on
   pushes to `main` or `master`; for another default branch, add it to their
   `push` triggers and record that as an exception.
4. With the maintainer, fill each HTML comment in AGENTS.md (scope, context,
   architecture, sources, data boundaries, formatting, and the names table),
   REVIEWING.md's package checks, and PACKAGE_REVIEW.md.
5. Check offline: `devtools::document()`, `devtools::test()`,
   `devtools::check()`, and the gate's tests if Node is available
   (`node --test .github/gate-tests/gate.test.mjs`,
   `node .github/gate-tests/mutate.mjs`). Then run the check with `--strict`
   and `--record` the profile.
6. Give the maintainer the settings checklist from
   [ci.md](../../references/ci.md): the ruleset (a PR before merging; the review
   statuses; any CI checks they want required), the Actions event policy for
   `pull_request_target`, GitHub Pages, and secrets.
