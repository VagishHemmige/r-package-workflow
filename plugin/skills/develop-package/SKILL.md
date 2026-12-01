---
name: develop-package
description: Write or change code, tests or documentation in an R package that follows the shared conventions of usRds, sRtr, CDCLocator and CDCAtlas - test first, pkg::fun(), generated docs, NEWS, live-test boundaries, and a pull request that reviewers and the review gate can act on. Use when implementing a fix or feature, writing tests, updating roxygen or NEWS, or preparing a PR in one of these packages.
---

# Develop in a package

The package's own `AGENTS.md` is the authority. This skill says how to read
it and what to check before handing work back; it does not replace it.

*The shared files linked below are in the plugin's `references/` and `assets/`
folders. If a link doesn't open in your app, read the same path in this
release, https://github.com/VagishHemmige/r-package-workflow/tree/v0.2.0/plugin,
or, to run its scripts, `git clone --depth 1 --branch v0.2.0
https://github.com/VagishHemmige/r-package-workflow` and use its `plugin/`.*

## 1. Read the package's rules first

At the branch you will work from, read `AGENTS.md`:

- its **shared development conventions** (between
  `<!-- Shared development conventions: ...` and
  `<!-- End of shared development conventions. -->`), and the table just
  before them naming the package's namespace exceptions, condition helpers
  and live-test procedure;
- its own sections: data and execution boundaries, scientific grounding,
  formatting, and how changes are approved.

If the package has no shared section yet, say so, and follow its own rules;
[conventions.md](../../references/conventions.md) summarizes the agreed decisions
(D1 to D9) for context, but the package's file is what applies there.

## 2. Work safely

- Work in an isolated clone, never in the maintainer's working copy or open
  R session.
- Run R in a fresh process without startup files (`Rscript --vanilla`), with
  the package's live-test and data-location variables unset. Check they are
  empty before loading the package; `.onLoad()` may map files when they are
  set.
- Never open restricted data, and never run live or real-data tests unless
  the maintainer asks for that run.

## 3. Make the change

The shared conventions, in the order they usually bite:

1. **Test first** (D9): for a bug, a test that fails before the fix; for new
   behavior, tests that specify it. Tests for `R/{name}.R` go in
   `tests/testthat/test-{name}.R`, bodies inside `test_that()`.
2. **Calls to other packages** as `pkg::fun()` in new or changed code (D3),
   except the names in the package's table. Columns as `.data$col` in
   data-masking verbs.
3. **Conditions**: the package's helpers if its table lists them (sRtr);
   otherwise keep its current style (D7).
4. **Formatting**: no unrelated style changes. Format touched files with Air
   only if the package's AGENTS.md says so (D6).
5. **Documentation**: roxygen2 for every user-facing function, `@noRd` for
   internal blocks, new topics in `_pkgdown.yml`. Before merge, Rd and
   NAMESPACE must match the code (D8): `devtools::document()` in isolation,
   or `/document` on the PR.
6. **NEWS**: a bullet for user-facing changes, none for a fix to unreleased
   code; correct that feature's entry instead (D1). No issue numbers in
   reader-facing text, except NEWS (D2).

Use the Posit skills only when the change touches their concern
(`testing-r-packages` and `review-testing` for tests, `cli` for messages,
`lifecycle` for deprecations), as the package's AGENTS.md lists.

## 4. Check and hand back

Run the focused tests, then `devtools::test()` and, for anything beyond a
small change, `devtools::check()`, all offline. Report what ran and its
result, and what remains for the maintainer: the exact live or real-data
commands, article rebuilds, and anything that may differ on Windows.

Show complete new files and a diff of every changed file, separating
generated changes from written ones. Get the maintainer's approval for each
behavior-changing file before committing.

## 5. The pull request

- If an assistant wrote it, one line of its own in the body:
  `<!-- pr-author: claude -->` (or `chatgpt`, `gemini`). The review gate then
  waits for the other two assistants' reviews.
- List each major decision (a definition, default, new argument, interface
  change, or choice between alternatives) under "Decisions for review", with
  the alternatives, or link where it was decided.
- `Fixes #N.` on its own line only when the PR should close that issue.

What [ci.md](../../references/ci.md) says about required checks and the review
gate explains why a PR may then wait.
