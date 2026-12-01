---
name: release-package
description: Prepare a release of an R package that follows r-package-workflow's conventions - sync check, NEWS, version, README and site, R CMD check, CRAN extra checks when going to CRAN, the GitHub release, and the return to a development version. Use for "release usRds 0.2.0", "get this ready for CRAN", "tag a release", or "what's left before we release".
---

# Release a package

A release is a set of steps the maintainer approves one at a time; nothing is
tagged, pushed, submitted or published without permission for that action.
If the Posit skill `create-release-checklist` is installed, use it to open the
release issue and tick items off there; this skill adds the steps specific to
these packages. For a CRAN release, also use `cran-extrachecks`.

*The shared files linked below are in the plugin's `references/` and `assets/`
folders. If a link doesn't open in your app, read the same path in this
release, https://github.com/VagishHemmige/r-package-workflow/tree/v0.2.0/plugin,
or, to run its scripts, `git clone --depth 1 --branch v0.2.0
https://github.com/VagishHemmige/r-package-workflow` and use its `plugin/`.*

## 1. Decide the version

Ask whether this is a patch, minor or major release, and whether it goes to
CRAN or only to GitHub. Before 1.0.0, a minor release may change interfaces;
say which user-facing changes NEWS records as breaking.

## 2. Check the conventions are current

Check the package against the shared files and its ruleset (the
manage-conventions skill, `sync_check.py --github`). A release should not
ship with the package behind the shared review files or CI; an **ahead**
difference should be carried to the plugin first, recorded as an exception,
or explicitly left for later. Check that the ruleset and the Actions event
policy are in place ([ci.md](../../references/ci.md)).

## 3. Prepare, on a release branch

1. **NEWS.md**: change the heading from `(development version)` or
   `x.y.z.9000` to the release version. Check each bullet against the
   conventions in AGENTS.md (function name early, issue in parentheses, one
   bullet per user-facing change, no separate bullet for a fix to
   unreleased code, no issue numbers outside NEWS). Group into "Breaking changes", "New
   features" and "Bug fixes" if the list is long. Propose rewording as a diff;
   don't rewrite silently.
2. **Version**: `usethis::use_version("minor")` (or `patch`, `major`), which
   edits DESCRIPTION and NEWS.
3. **Documentation**: `devtools::document()`; render README.md from
   README.Rmd (`devtools::build_readme()`) when its examples need nothing
   live or restricted, otherwise list it for the maintainer;
   `pkgdown::check_pkgdown()`.
4. **CITATION.cff and inst/CITATION**, where the package has them: the
   version and date.
5. **Checks**, in a fresh process with the live-test variables unset:
   `devtools::check()`, `urlchecker::url_check()`, and
   `devtools::spell_check()` when the package has `inst/WORDLIST`. Report
   each result.
6. **Live checks**: list, for the maintainer, the exact commands for the
   package's live tests on real data or services, with the variables they
   need. Don't run them.

Open the PR "Release x.y.z", with "Decisions for review" for anything the
maintainer must settle. It needs the review gate like any other PR.

## 4. After the merge (each step with permission)

- Tag and publish the GitHub release from the merged commit:
  `usethis::use_github_release()`, which takes the notes from NEWS.
- For CRAN: `devtools::submit_cran()` after the `cran-extrachecks` review,
  then wait for acceptance before tagging.
- Check the pkgdown site rebuilt and shows the new version.
- Return to development: `usethis::use_dev_version(push = FALSE)`, which adds
  `.9000` and a new NEWS heading, in its own small PR.

## 5. Report

What was released, the commit and tag, which checks ran and their results,
which live checks remain with the maintainer, and anything deferred.
