---
name: explain-ci
description: Explain the GitHub Actions setup of usRds, sRtr, CDCLocator, CDCAtlas or another package following the same conventions - what each workflow does and what starts it, what actually blocks a merge, and why a pull request is waiting, pending, action_required or failing. Use for "why is my PR stuck", "what does this workflow do", "why didn't the gate run", "which checks are required", or "what changes on 2 December".
---

# Explain a package's CI

The maintainer can't keep every workflow in his head, so this skill answers
from evidence: the workflow files at the relevant revision, the ruleset that
decides what blocks a merge, and the PR's actual statuses and runs. It reads;
it changes nothing.

*The shared files linked below are in the plugin's `references/` and `assets/`
folders. If a link doesn't open in your app, read the same path in this
release, https://github.com/VagishHemmige/r-package-workflow/tree/v0.2.0/plugin,
or, to run its scripts, `git clone --depth 1 --branch v0.2.0
https://github.com/VagishHemmige/r-package-workflow` and use its `plugin/`.*

Background for every answer: [ci.md](../../references/ci.md) (principles, the
review gate's headings and markers, the 2 December 2026 policy, and a
table of why PRs wait), and the `ci` entries of
[canonical.json](../../assets/scripts/canonical.json) (what each shared workflow
does, what starts it, what it needs).

## "What does this workflow do?"

Read the workflow file at the package's default branch, not the plugin's
copy: packages can be behind or ahead. Say what starts it, what it runs,
what it can write, which check names it publishes, and whether the ruleset
requires them. If it is a shared workflow, say how the package's copy
differs from the plugin's (run the check below).

## "Why is this PR waiting?"

Gather, for the PR's current head SHA, in this order:

1. The required checks: `gh api repos/OWNER/REPO/rules/branches/BRANCH`
   (the `required_status_checks` rule).
2. The statuses and check runs on the head:
   `gh api repos/OWNER/REPO/commits/SHA/status` and
   `gh api repos/OWNER/REPO/commits/SHA/check-runs`.
3. The PR's body (its `pr-author` line) and review comments, if a review
   status is pending.
4. Recent runs of the gate: `gh api "repos/OWNER/REPO/actions/runs?head_sha=SHA"`.

Then match what you see against the table in [ci.md](../../references/ci.md) and
answer with: what is waiting, why, the evidence (names, SHAs, run links), and
the one next action. Separate what is required from what is merely pending
or failing: a failing check that isn't required doesn't block the merge.

## "Is this package's CI what we agreed?"

```sh
python3 <plugin>/assets/scripts/sync_check.py PATH/TO/PACKAGE --github
```

`<plugin>` is the installed plugin's folder, two levels above this skill's
`SKILL.md`, or `plugin/` in a clone of the repository.

([sync_check.py](../../assets/scripts/sync_check.py), with the canonical files in
[assets/package/](../../assets/package/); add `--profile` with the
package's draft profile from the plugin repository's `packages/` folder if
the package has none yet.) It reports each shared workflow as in sync,
behind, ahead or differing, and compares the review statuses the gate sets
with those the ruleset requires. Explain the result in plain words; propose
changes through manage-conventions.

## Settings are the maintainer's

Rulesets, Actions event policies and secrets are changed by the maintainer
in the repository's settings. Say exactly what to change and why; don't
change them, even with access.
