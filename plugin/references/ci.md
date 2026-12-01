# CI conventions

What runs on GitHub Actions in the packages, what blocks a merge, and why a
pull request might be waiting. The shared workflows, with what starts each,
what it does and what it needs, are listed in
[canonical.json](../assets/scripts/canonical.json) (the `ci` entries).

## Principles

- **CI is offline.** No shared workflow sets a package's live-test variable,
  so tests needing real data or live services skip. Restricted data never
  reach CI. CDCLocator and CDCAtlas also have a `live-tests.yaml` for their
  public services, run by hand or by label; usRds's and sRtr's real-data
  tests are run by the maintainer only.
- **Checks report; they don't fix.** `document-check` fails on stale
  documentation but never commits. `test-coverage` reports, never fails on a
  low number. Only `/document` commits, and only on a maintainer's comment.
- **Every push to a PR is reviewed by the assistants that didn't write it**,
  through the review gate, once the ruleset requires its statuses.
- **Read-only unless a job needs more**, and then only that job.

## A workflow sets a status; the ruleset decides whether it blocks

A check or status blocks a merge only if the default branch's ruleset
requires it by name. Required names are job names, not workflow names: R CMD
check publishes `macos-latest (release)`, `windows-latest (release)`,
`ubuntu-latest (devel)`, `ubuntu-latest (release)` and
`ubuntu-latest (oldrel-1)`; the gate publishes `ChatGPT review`,
`Gemini review` and `Claude review`.

On 30 November 2026 (read with `sync_check.py --github`):

| Package | Statuses its gate sets | Required by its ruleset |
|---|---|---|
| usRds | ChatGPT, Gemini, Claude | ChatGPT, Gemini |
| sRtr | ChatGPT, Gemini | ChatGPT |
| CDCLocator | ChatGPT | none |
| CDCAtlas | ChatGPT, Gemini | none |

No package required R CMD check or document-check, so a failing check
didn't block a merge anywhere. Whether to require them is the maintainer's
choice.

Two rules for changing a ruleset:

- Require a status only once the gate on the default branch sets it. A
  required status that nothing sets leaves every PR waiting forever.
- Don't require `gate-tests` (`review-gate-tests.yaml`): its path filter
  means it often doesn't start, and a required check that never starts
  blocks the merge.

## The review gate

`chatgpt-review-gate.yaml` sets one status per assistant on each PR's head
commit. Each is pending until that assistant's review of that exact commit is
posted by an account with write access, then success. A review counts only if
its first line is the assistant's heading and one line is exactly its marker:

| Assistant | First line | Marker line |
|---|---|---|
| ChatGPT | **Automated ChatGPT review** (bold or a heading) | `<!-- pkg-automated-review:<head sha>:<base sha> -->` |
| Gemini (Antigravity) | Automated review by Antigravity (Gemini) | `<!-- antigravity-pr-review:<owner>/<repo>:<PR>:<head sha> -->` |
| Claude | Automated review by Claude | `<!-- claude-pr-review:<owner>/<repo>:<PR>:<head sha> -->` |

`pkg` is the package name in lower case; SHAs are the full 40 characters. A
line `<!-- pr-author: claude -->` (or `chatgpt`, `gemini`) on its own in the
PR body exempts that assistant: its status reads "Exempt: written by ...".
The workflow's header comment is the full specification; `.github/gate-tests/`
tests it.

## GitHub's pull_request_target policy (from 2 December 2026)

From 2 December 2026, GitHub blocks `pull_request_target` workflows in public
repositories unless an Actions event policy allows them (Settings > Actions >
Policies, scoped to the workflow file). Two shared workflows use it:

- `chatgpt-review-gate.yaml` (usRds's version; the older gates in sRtr,
  CDCLocator and CDCAtlas use `pull_request`): without the policy, pushes and
  PR edits start no run, and statuses update only when a comment arrives.
- `format-suggest.yaml` (CDCLocator and CDCAtlas): without the policy, Air's
  suggestions stop.

## Why is this PR waiting?

| What you see | Usual reason | What to do |
|---|---|---|
| A review status pending after the review was posted | The review is of an earlier commit, its first line or marker doesn't match exactly, or it was posted by an account without write access | Compare the comment with the gate's headings and markers ("The review gate", above); re-post for the current head |
| Every review status pending after a push | A new head needs new reviews | Wait for or request the reviews of the new head |
| Checks "action_required" after `/document` | Its commit was pushed with `GITHUB_TOKEN`, so its checks may wait for approval | Checks tab, "Approve workflows to run", or re-run R-CMD-check and document-check by hand on the PR branch |
| No gate run after a push, from 2 December 2026 | The Actions event policy doesn't allow `pull_request_target` for the gate | Add the policy; until then, statuses update when a comment arrives |
| A required status that never appears | The ruleset requires a name no workflow sets (for example a reviewer the gate doesn't know, or a workflow name instead of a job name) | Correct the ruleset |
| `/document` refuses to run | The PR is closed or from a fork, or the comment was more than `/document` (it must be alone, or followed by a space) | Regenerate locally with `devtools::document()` |
| Two PRs share a head commit and one shows the other's review | Commit statuses belong to the commit, not the PR (usRds #139) | Check those PRs by hand |

## Secrets

Workflows read secrets as `${{ secrets.NAME }}` and never print, log or commit
them. Each package's AGENTS.md names the secrets its CI holds (for example
CDCAtlas's `CENSUS_API_KEY`). The shared workflows need none beyond the
automatic `GITHUB_TOKEN`.
