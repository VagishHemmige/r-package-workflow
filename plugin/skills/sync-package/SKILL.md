---
name: sync-package
description: Compare an R package with r-package-workflow's shared conventions (AGENTS.md conventions block, review files, CI workflows, review gate, ignore files) and say, file by file, whether the package is behind, ahead or needs a package-specific region. Use for "is this package up to date with our conventions", "sync the CI", "what has drifted", "carry this change to the other packages", or before a release.
---

# Sync a package with the shared conventions

The plugin holds one canonical copy of each shared file; each package keeps
its own. This skill finds where they differ and decides, with the maintainer,
which way each difference should go. Read [sharing.md](references/sharing.md)
first: it explains the four ways a file is shared, the markers and the
placeholders.

## 1. Run the check

The package directory is only read. Work on an isolated clone, not the
maintainer's working copy.

```sh
python3 <this skill>/assets/scripts/sync_check.py PATH/TO/PACKAGE > sync-report.md
```

The script is [sync_check.py](assets/scripts/sync_check.py); the list it
checks is [canonical.json](assets/scripts/canonical.json), and the
canonical files are in [assets/package/](assets/package/). It needs only
Python 3. If DESCRIPTION's URL doesn't name the GitHub owner, or git can't
tell the default branch, pass `--owner` and `--branch`. If Python is not
available, compare each file in `canonical.json` by hand against
`assets/package/`, replacing the placeholders, and say the check was manual.

## 2. Classify every difference

For each file the report marks `differs`, `missing`, `missing lines` or `no
shared block`, decide which it is:

- **Behind**: the plugin has the newer convention. Bring it in.
- **Ahead**: the package improved the convention. Carry it into the plugin.
- **Package-specific**: the package needs something different. Move it into
  a package-specific region (exact files) or outside the shared block (block
  files). If no region fits, the plugin needs one.
- **First sync**: the only difference is that the package predates the
  markers (no `# >>> package-specific` region, legacy REVIEWING.md markers,
  no shared block in AGENTS.md). Add the markers around the existing
  package-specific text; don't rewrite it.

Decide by evidence, not by which version looks better: the file's git history
in the package (`git log -p --follow -- FILE`, with a bounded fetch if the
clone is shallow) and in the plugin repository, whether the same change
appears in another package, and the PR that introduced it. Quote the evidence.
When the direction is unclear, ask the maintainer and show the diff; don't
guess. A shared block in AGENTS.md that is missing entirely is a first sync:
propose placing the plugin's block, and point out any rule in the package's
own sections that the block now duplicates or contradicts.

## 3. Report

Start with one line: package, its commit, plugin version, date. Then:

1. A table: file, status, direction (behind, ahead, package-specific, first
   sync), and the one-line evidence.
2. For **ahead** changes: the exact text to carry into the plugin, and which
   other packages it would then reach.
3. Conventions that need a maintainer decision, together (see the open
   decisions in [conventions.md](references/conventions.md)).
4. Workflows the package runs that aren't shared (anything in
   `.github/workflows/` not in `canonical.json`), so the maintainer sees the
   whole of its CI. Note any that another package also runs.
5. Settings the files can't show, as a checklist for the maintainer: the
   branch ruleset's required checks, and the Actions event policy for
   `pull_request_target` workflows (see [ci.md](references/ci.md)).

## 4. Propose the changes

Draft each change as a branch with a diff; nothing is pushed or posted
without the maintainer's permission for that action.

- **Package PR**: one PR per package, titled "Sync with r-package-workflow
  X.Y.Z". Generate the plugin's versions with
  `sync_check.py PACKAGE --create OUT` for missing files, and edit differing
  files by hand so package-specific regions survive. Keep first-sync marker
  changes in their own commit, so reviewers can see they changed no rule.
  List under "Decisions for review" any convention the package adopts for the
  first time (for example Air in a package that didn't use it).
- **Plugin PR**: for ahead changes, edit the canonical file in
  `plugin/assets/package/`, record the reason in
  `plugin/references/conventions.md`, bump the plugin's version in all three
  manifests, and run `python3 build_skills.py` and `python3 check_links.py`.
  Then sync each other package.

A shared workflow or review rule changes every package. Don't carry a change
across on one package's evidence alone when the maintainer hasn't seen it.
