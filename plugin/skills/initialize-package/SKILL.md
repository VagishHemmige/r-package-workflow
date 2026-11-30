---
name: initialize-package
description: Create a new R package to r-package-workflow's shared conventions, or bring an existing package up to them for the first time - AGENTS.md, review files, offline CI with gated live tests, the three-assistant review gate, Air, and the GitHub settings the files can't hold. Use for "start a new package", "set up this package like the others", or "add our CI and review files to this repository".
---

# Set up a package to the shared conventions

[conventions.md](references/conventions.md) says what every package has and
why; [sharing.md](references/sharing.md) explains how the shared files are
kept in step afterwards. Read both before starting. For an existing package
that already has some of the files, use sync-package instead: it
distinguishes a package that is behind from one that has improved on a
convention, which this skill does not.

## 1. Ask before creating anything

Ask the maintainer, in one message:

1. The package name, title and a two-sentence description.
2. What data it touches: restricted files users supply (like usRds and
   sRtr), public services or APIs (like CDCLocator and CDCAtlas), or none.
   This decides the live-test variables and the data boundaries in AGENTS.md.
3. Whether live tests need anything besides `PKG_LIVE_TESTS=true`, such as a
   data folder (usRds uses `USRDS_WD`) or credentials, and which secrets CI
   will hold.
4. The GitHub owner and whether the repository exists yet.
5. Co-authors and their roles.

Creating a GitHub repository, pushing, and changing repository settings each
need the maintainer's permission for that action.

## 2. Create the package skeleton (new packages)

In an isolated directory, in a fresh R session without startup files:

```r
usethis::create_package("PATH/Name", open = FALSE)
usethis::use_mit_license()
usethis::use_testthat(3)
usethis::use_readme_rmd()
usethis::use_news_md()
usethis::use_pkgdown()
usethis::use_package_doc()
```

Fill DESCRIPTION: `Authors@R` with ORCID where known, `URL` and `BugReports`
pointing to GitHub, `Depends: R (>= 4.1.0)` (for the base pipe),
`Roxygen: list(markdown = TRUE)`, `Config/testthat/edition: 3`. Add the
GitHub URL before step 3, because the shared files take the owner from it.

## 3. Add the shared files

```sh
python3 <this skill>/assets/scripts/sync_check.py PATH/Name --create PATH/Name
```

[sync_check.py](assets/scripts/sync_check.py) writes every shared file the
package lacks, rendered with its name, owner and default branch (pass
`--owner` or `--branch` if it can't tell). The sources are in
[assets/package/](assets/package/). Then append the required lines to
`.Rbuildignore` and `.gitignore` (the script writes them only when the file
is missing; `usethis` will have created both) and run the check without
`--create`: every file should be in sync or package-owned.

## 4. Fill in the package's own sections

With the maintainer, replace each HTML comment in:

- **AGENTS.md**: scope, context and decisions, architecture, scientific
  grounding, data and execution boundaries, documentation maintenance. Leave
  the shared block between `<!-- >>> shared: working-conventions` and
  `<!-- <<< shared: working-conventions -->` as it is; a rule that differs
  for this package goes in its own section, and anything that contradicts the
  shared block is a question for the maintainer.
- **REVIEWING.md**: the package-specific checks after the shared core.
- **PACKAGE_REVIEW.md**: the review team and each numbered section.
- **tests/testthat/helper-live.R**: add any data-location variable to the
  condition.
- The package-specific regions in `R-CMD-check.yaml`, `test-coverage.yaml`
  and `coverage-summary.R`: say what skips on CI and why.

Show each filled file in full for approval.

## 5. Check locally

In a fresh process with `PKG_LIVE_TESTS` unset:

```r
devtools::document()
devtools::test()
devtools::check()
pkgdown::check_pkgdown()
```

and `air format .` on the R files. Report what ran and its result. Run the
review gate's tests if Node 20 or later is available:
`node --test .github/gate-tests/gate.test.mjs` and
`node .github/gate-tests/mutate.mjs`.

## 6. Settings the files can't hold

Give the maintainer this checklist (details in [ci.md](references/ci.md)):

- A branch ruleset on the default branch requiring a pull request and the
  status checks `R-CMD-check`, `document-check`, `ChatGPT review`,
  `Gemini review` and `Claude review`.
- An Actions event policy allowing `pull_request_target` for
  `chatgpt-review-gate.yaml` and `format-suggest.yaml` (required for public
  repositories from 2 December 2026).
- GitHub Pages serving the `gh-pages` branch, once the pkgdown workflow has
  run.
- Repository secrets for any live workflow.
- Each assistant's own review automation, configured outside the repository
  to post with the heading and marker the gate expects.

## 7. First pull request

If the repository already existed, put everything on a branch and open one
PR, "Set up r-package-workflow conventions", listing under "Decisions for
review" each convention the package adopts for the first time. A new
repository's first commit can go straight to the default branch, with the
maintainer's permission, before the ruleset is switched on.
