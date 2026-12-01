---
name: audit-package
description: Run a whole-package review of usRds, sRtr, CDCLocator, CDCAtlas or another package following the same conventions, only when the maintainer commissions one, using the package's own PACKAGE_REVIEW.md with its independent reviewer roles and the Posit skills each role needs. Use for "commission a full review", "audit the package", "whole-package review". Not for routine PR or issue reviews.
---

# Commissioned whole-package review

A whole-package review is rare, slow and thorough, so it is kept apart from
routine reviews: nothing here loads unless the maintainer commissions one.
Its presence in a package does not start a review or widen any permission.

*The shared files linked below are in the plugin's `references/` and `assets/`
folders. If a link doesn't open in your app, read the same path in this
release, https://github.com/VagishHemmige/r-package-workflow/tree/v0.2.0/plugin,
or, to run its scripts, `git clone --depth 1 --branch v0.2.0
https://github.com/VagishHemmige/r-package-workflow` and use its `plugin/`.*

## 1. Confirm the commission

Ask the maintainer, if they haven't said: the package and commit to freeze,
whether this resumes an earlier review or starts fresh, which parts are in
scope (code, scientific definitions, website and articles, tests and CI,
open issues), and whether findings may be posted or only reported.

## 2. Follow the package's protocol

Read the package's `PACKAGE_REVIEW.md`, `REVIEWING.md` and `AGENTS.md` at the
frozen commit. `PACKAGE_REVIEW.md` names the reviewer roles (clinical,
statistical, coding, librarian and others the package needs), what each
reads, and the order of the work. It is the authority; this skill only adds
what the protocols share.

If the package has none, use the outline in
[PACKAGE_REVIEW.md](../../assets/package/PACKAGE_REVIEW.md), say so, and ask the
maintainer for the roles before starting.

## 3. What every whole-package review does

- **Independent first passes.** Each role forms its findings without seeing
  the others'; reconcile afterwards. Where the session can start separate
  reviewers, give each only its role's packet.
- **Skills by role, recorded.** Load the Posit skills each role needs, and
  only those: `critical-code-reviewer` and `review-testing` for code and
  tests, `cli`, `lifecycle` and `cran-extrachecks` where the package touches
  them, `quarto-authoring` and `alt-text` for the site. Record which skills
  each role applied, and any that were unavailable.
- **Sources over memory.** Verify each scientific definition against its
  authoritative source and edition; a missing source is a gap, not a
  confirmation.
- **The site as a reader meets it.** Read the website without hints, at
  desktop and narrow widths, and check each figure in context against what
  the code produces.
- **Tests that last.** Propose concrete tests and CI changes for every gap,
  as code, rather than describing them.
- **Every open issue reconciled.** Still present, fixed, duplicate, or
  blocked on what.
- **Report first.** Deliver the consolidated report before posting anything,
  and post only with permission, using the package's templates.

The shared review core's rules on data still apply throughout: no
restricted data, no aggregate that could reveal a suppressed cell, no live
tests unless the maintainer runs them.
