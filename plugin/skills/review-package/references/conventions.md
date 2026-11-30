# Package conventions

What the packages that use r-package-workflow share, where each part was
decided, and what each package keeps for itself. The conventions are still
evolving; [sharing.md](sharing.md) says how a change made in one package
reaches the others.

## Where the rules are decided

The rules themselves are decided in the packages' own issues and pull
requests, not in this plugin. The plugin holds the agreed text so it can
create a new package from it and check each package against it.

- **Development conventions**: usRds issue #143, decisions D1 to D9 (30
  November 2026), merged into usRds's AGENTS.md by usRds PR #144. Ported to
  the other three by sRtr #316, CDCAtlas #201 and CDCLocator #31.
- **Review core and the PR and issue review files**: usRds's REVIEWING.md,
  PR_REVIEW.md and ISSUE_REVIEW.md, which gathered improvements from sRtr
  #314, CDCAtlas and usRds PRs #141 and #142. Ported by sRtr #315, CDCAtlas
  #199 and #200, CDCLocator #28 to #30.
- **Review gate**: usRds's `chatgpt-review-gate.yaml` and its tests (usRds
  #141): three statuses, an author exemption, `pull_request_target`.

The decisions in short:

| | Decision |
|---|---|
| D1 | NEWS.md gets no separate bullet for a fix to unreleased code; correct the feature's entry. |
| D2 | Reader-facing documentation (README, help, messages, articles) does not mention issue or PR numbers; NEWS and working records may. |
| D3 | New or changed code calls other packages as `pkg::fun()`; each package lists its namespace exceptions. |
| D4 | Generated data stays package-specific. |
| D5 | AGENTS.md and the review files can become unlinked pkgdown pages; don't call them private. |
| D6 | Shared: no unrelated style or formatting changes. Whether a package formats touched files stays local: Air in CDCAtlas and CDCLocator, on request in usRds and sRtr. |
| D7 | Condition helpers where a package has them (sRtr); the others keep their current conditions. |
| D8 | One shared procedure for generated documentation: `devtools::document()` in isolation or `/document` on a trusted PR from the repository. |
| D9 | Tests before code, for bugs and new behavior. |

## What every package shares

- **AGENTS.md**: the "Shared development conventions" section, between the
  markers `<!-- Shared development conventions: ...` and
  `<!-- End of shared development conventions. -->`, with a table just before
  it naming the package's namespace exceptions, condition helpers and live-test
  procedure. Everything else in AGENTS.md is the package's own.
- **REVIEWING.md**: the shared review core, between `<!-- Shared review core:
  ...` and `<!-- End of the shared review core. -->`, then the package's own
  checks.
- **PR_REVIEW.md and ISSUE_REVIEW.md**: identical apart from the package name.
- **CI**: R CMD check, document-check, test coverage, `/document`, Dependabot,
  the review gate and its tests. Lines that differ by package (what skips on
  CI, Air's suggestion severity) come from the package's profile.
- **Offline CI.** Tests needing real data or live services run only when the
  package's live-test variable is set; CI never sets it.
- **Credentials stay local.** `.Renviron` and `.env` are git-ignored (new in
  the plugin: none of the four packages ignored them on 30 November 2026,
  though CDCLocator and CDCAtlas read credentials from environment variables).

## What each package keeps for itself

Recorded in its profile (`.github/r-package-workflow.json`) where the shared
files need it, otherwise in its own files:

- How it formats code (D6), and Air's suggestion severity if it uses Air.
- Its live-test variable, guard and procedure (usRds and sRtr: restricted
  files the maintainer tests by hand; CDCLocator and CDCAtlas: public services,
  with a `live-tests.yaml` run on request).
- Data regeneration (D4): the maintainer by hand in usRds, a workflow in sRtr,
  approval and a crosswalk check in CDCAtlas.
- Its scientific sources, data-use boundaries, package-specific review checks,
  whole-package review team, issue forms and extra workflows (sRtr's
  data-guard, dictionary and regeneration workflows; usRds's tools-check;
  CDCAtlas's data-raw check and `/render`).
- Whether it has `.claude/` files (only CDCAtlas so far).

## Decisions about the plugin itself

30 November 2026, by the maintainer:

1. Shared text stays inside each package, between its markers. Packages don't
   point outside themselves for rules.
2. CI stays as full copies in each package for now, not reusable workflows,
   while the approach is explored.
3. The plugin is in `plugin/`; six skills: develop, review, audit, CI,
   conventions and release.

Changed in the plugin, not yet decided in the packages, so each sync PR lists
them under "Decisions for review":

- `/document` checks that the PR is open and from the repository before
  running its code, as CDCAtlas's `/render` does. This implements D8's
  "trusted PR from this repository".
- The `/document` header says that checks on its commit wait as
  `action_required`; the packages' copies say no workflows start, which
  CDCAtlas PR #194 showed was not what happens.
- The review gate's comment cites `VagishHemmige/usRds#139` in full, so the
  reference is right in every repository.
- `.Renviron` and `.env` in `.gitignore`.
