# R Package Workflow

**Website:** https://vagishhemmige.github.io/r-package-workflow (the
conventions, every CI workflow, why a PR waits, and each package's current
status)

Version 0.2.0, under development. The conventions that
[usRds](https://github.com/VagishHemmige/usRds),
[sRtr](https://github.com/VagishHemmige/sRtr),
[CDCLocator](https://github.com/VagishHemmige/CDCLocator) and
[CDCAtlas](https://github.com/VagishHemmige/CDCAtlas) share, kept in one
place, and a plugin for Claude, ChatGPT/Codex and Gemini that applies them.
For R analysis projects rather than packages, see
[r-analysis-workflow](https://github.com/VagishHemmige/r-analysis-workflow).

## How the conventions are kept

- **Rules are decided in the packages**, in their own issues and PRs (the
  development conventions in [usRds #143](https://github.com/VagishHemmige/usRds/issues/143)).
  The plugin holds the agreed text.
- **Each package keeps its own full copy** of every shared file, so the rules
  are readable in the repository at the commit being reviewed. Nothing points
  outside the package.
- **A check compares each package with the plugin**, using a small profile in
  the package (`.github/r-package-workflow.json`) for what legitimately
  differs, and a record of the release it adopted, so it can tell a package
  that is behind from one that has improved on a convention. It also compares
  the reviews the gate asks for with what the repository's ruleset requires.

See [conventions.md](plugin/references/conventions.md) and
[sharing.md](plugin/references/sharing.md).

## Skills

| Skill | Use it to |
|---|---|
| `develop-package` | Write or change code, tests or documentation, and open a PR reviewers can act on |
| `review-package` | Review a PR or issue with the package's own review files, posted under the reviewing assistant's own heading and marker |
| `audit-package` | Run a commissioned whole-package review |
| `explain-ci` | Explain a workflow, what blocks a merge, or why a PR is waiting |
| `manage-conventions` | Check a package, prepare a sync PR, carry an improvement to the others, or set up a new package |
| `release-package` | Prepare a release |

## Install

- **Claude Code:** `claude plugin install r-package-workflow --marketplace VagishHemmige/r-package-workflow`
- **Claude** (web, desktop, Cowork): Customize → Plugins → Add → Add marketplace → Add from a repository, `VagishHemmige/r-package-workflow`.
- **Codex:** `codex plugin marketplace add VagishHemmige/r-package-workflow`, then `codex plugin add r-package-workflow@r-package-workflow`.
- **ChatGPT:** Plugin Creator, pointed at the `plugin/` folder of this repository.
- **Gemini CLI:** clone this repository and run `gemini extensions install ./plugin`.

None of these routes has been tested with this plugin yet; they work for
[figure-design](https://github.com/VagishHemmige/figure-design), which has the
same layout.

## Layout

| Path | What it is |
|---|---|
| `plugin/` | The plugin, the only folder an install copies: six skills, the shared `references/` and `assets/` they link to (one copy of each file), and a manifest for each app (`plugin.json`, `.codex-plugin/plugin.json`, `.claude-plugin/plugin.json`, `gemini-extension.json`) |
| `plugin/assets/package/` | The canonical shared files, as a package holds them |
| `plugin/assets/scripts/` | `canonical.json` (the list of shared files and per-package values) and `sync_check.py` (the check) |
| `packages/` | The member packages, and a draft profile for each until it adopts |
| `site/` | The website; `site/scripts/build_data.py` generates its CI and status pages from the files above |
| `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json` | Marketplace files pointing Claude and Codex at `plugin/` |
| `check_links.py` | Checks that every link resolves and stays inside `plugin/`, that each shared file exists once, and that the manifests agree |
| `.github/` | The plugin's CI (manifests, links, tests of the check, a site render) and the website's publishing |

Each shared file exists once, in `plugin/references/` or `plugin/assets/`;
skills link to it there. Run `python3 check_links.py` after changing links.
When the version changes, change it in the four manifests, in
`canonical.json`'s `release`, and in each skill's fallback link to the
release (`check_versions.py` checks all of them). After a release merges, tag
it `vX.Y.Z`: installed skills fall back to that tag, so they read the files
of the release they came from.

## License

MIT; see [LICENSE](LICENSE).
