# CI conventions

What runs on GitHub Actions in every package, what it needs, and what is left
to each package. The list of shared workflows, with what starts each and what
it needs, is in [canonical.json](../assets/scripts/canonical.json) (the `ci`
entries); the plugin's website renders it as a table.

## Principles

- **CI is offline.** No workflow sets `PKG_LIVE_TESTS`, so tests needing real
  data or live services skip. Restricted data never reaches CI. Where a
  package has live checks of a public service, they run in a separate
  workflow started by hand (CDCLocator's and CDCAtlas's `live-tests.yaml`).
- **Checks report; they don't fix.** `document-check` fails on stale
  documentation but never commits; `format-suggest` suggests but never fails;
  `test-coverage` reports but never fails on a low number. The one workflow
  that commits, `pr-commands` (`/document`), runs only on a maintainer's
  comment.
- **Every push to a PR is reviewed by the assistants that didn't write it.**
  The review gate enforces this through required status checks.
- **Workflow permissions are read-only unless a job needs more**, and then
  only that job gets it.

## Branch ruleset for the default branch

Set once per repository (Settings > Rules > Rulesets), targeting the default
branch:

- Require a pull request before merging.
- Require status checks: `R-CMD-check` for each matrix entry you rely on,
  `document-check`, and the review gate's three statuses `ChatGPT review`,
  `Gemini review` and `Claude review`.
- Block force pushes.

Don't make `review-gate-tests` required: its paths filter means it often
doesn't start, and a required check that never starts blocks the merge.

## The review gate

`chatgpt-review-gate.yaml` sets three commit statuses on each PR's head
commit. Each is pending until that assistant's review of that exact commit is
posted, then success. A review counts only if its first line is the
assistant's heading and one line is exactly its marker:

| Assistant | Heading | Marker |
|---|---|---|
| ChatGPT | **Automated ChatGPT review** | `<!-- pkg-automated-review:<head sha>:<base sha> -->` |
| Gemini (Antigravity) | Automated review by Antigravity (Gemini) | `<!-- antigravity-pr-review:<owner>/<repo>:<PR>:<head sha> -->` |
| Claude | Automated review by Claude | `<!-- claude-pr-review:<owner>/<repo>:<PR>:<head sha> -->` |

`pkg` is the package name in lower case. Only comments from accounts with
write access count. A PR body line `<!-- pr-author: claude -->` (or `chatgpt`,
`gemini`) exempts that assistant. The workflow's header comment is the full
specification; `.github/gate-tests/` tests it.

Known limitation: a commit status belongs to the commit, not the PR, so two
open PRs with the same head commit share statuses. Check such PRs by hand.

## GitHub's pull_request_target policy (from 2 December 2026)

From 2 December 2026, GitHub blocks `pull_request_target` workflows in public
repositories unless an Actions event policy allows them. Two shared workflows
use it:

- `chatgpt-review-gate.yaml`: without the policy, pushes and PR body edits
  start no run. Statuses still update when a review comment arrives, so a new
  head stays unmergeable until reviewed, but a changed author line takes
  effect only at the next comment or a manual run.
- `format-suggest.yaml`: without the policy, Air's suggestions stop.

To allow them: Settings > Actions > Policies, add an event policy for
`pull_request_target` scoped to each of these workflow files. Check the
current wording in GitHub's documentation before relying on this description.

## Secrets

Workflows read secrets as `${{ secrets.NAME }}` and never print, log or commit
them. Each package's AGENTS.md names the secrets its CI holds (for example
CDCAtlas's `CENSUS_API_KEY`). The shared workflows need none beyond the
automatic `GITHUB_TOKEN`.

## Left to each package

Not shared, because they differ for good reason: `pkgdown.yaml` (site
build), `live-tests.yaml`, data-guard and regeneration workflows (sRtr's
`data-guard.yaml`, `regenerate-data.yaml`, `dictionary-check.yaml`;
CDCAtlas's `data-raw.yaml`; usRds's `tools-check.yaml`), and extra
`pr-commands` jobs. sync-package lists them so the maintainer can see what
each package runs; when two packages converge on one, it becomes a candidate
for sharing.
