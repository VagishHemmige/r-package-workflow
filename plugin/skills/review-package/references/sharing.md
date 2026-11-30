# How shared files work

Every package keeps its own copy of each shared file, so a package can be
read, built and checked on its own. The plugin holds the canonical version.
[sync_check.py](../assets/scripts/sync_check.py) compares the two;
[canonical.json](../assets/scripts/canonical.json) lists every shared file and
how it is compared.

## Four ways a file is shared

- **exact**: the whole file is the same in every package, apart from the
  package name and other placeholders. A workflow or script can hold one or
  more package-specific regions, which are not compared:

  ```
  # >>> package-specific (sync-package skips this block)
  # Offline tests only: USRDS_LIVE_TESTS is not set here ...
  # <<< package-specific
  ```

- **block**: only a named block of a Markdown file is shared; the rest belongs
  to the package. `AGENTS.md` shares `working-conventions` and `REVIEWING.md`
  shares `review-core`:

  ```
  <!-- >>> shared: review-core (r-package-workflow)
  ... -->
  ## Shared review core
  ...
  <!-- <<< shared: review-core -->
  ```

  REVIEWING.md files written before the plugin, which use `## Shared review
  core` and `<!-- End of the shared review core. -->`, are still recognized.
  sync-package replaces those with the new markers on the first sync.

- **lines**: each listed line must be present; others may be added
  (`.Rbuildignore`, `.gitignore`).

- **template**: created once by initialize-package, then owned by the package
  and never compared (`PACKAGE_REVIEW.md`, `helper-live.R`).

## Placeholders

`{{Package}}` (the name in DESCRIPTION), `{{pkg}}` (lower case), `{{PKG}}`
(upper case, for environment variables such as `{{PKG}}_LIVE_TESTS`),
`{{owner}}` (the GitHub owner, from DESCRIPTION's URL), `{{default_branch}}`
and `{{date}}`. Only these exact names are replaced, so GitHub's
`${{ ... }}` expressions in workflows are never touched.

## When a package and the plugin differ

A difference has a direction, and the script can't tell which:

- **The package is behind**: the plugin has a newer convention. Bring the
  plugin's version into the package with a pull request.
- **The package is ahead**: someone improved the convention in this package.
  Carry the change into the plugin, then to every other package. This is how
  conventions evolve; the improvement is not lost by syncing over it.
- **The package needs something different**: move it into a package-specific
  region (exact files) or outside the shared block (block files). If no
  region fits, the plugin needs one; change the plugin.

Evidence for the direction: the git history of the file in both repositories
(which changed last, and in which PR), whether the change appears in any other
package, and the commit message or PR that introduced it. When it is unclear,
ask the maintainer and show the diff.

A change to the plugin's canonical files is a change to every package. Make it
in the plugin repository first, by pull request, with a new plugin version;
then sync each package. Record the reason in [conventions.md](conventions.md).
