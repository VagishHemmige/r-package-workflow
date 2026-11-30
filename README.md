# R Package Workflow

Version 0.1.0, a first draft under review. A plugin for Claude, ChatGPT/Codex
and Gemini that keeps a family of R packages on one shared, evolving set of
conventions: working guidance for people and assistants, review standards, CI
workflows, and a review gate that needs every push reviewed by the assistants
that didn't write it.

It was built from four packages that already shared these conventions by
copying, and had drifted: [usRds](https://github.com/VagishHemmige/usRds),
[sRtr](https://github.com/VagishHemmige/sRtr),
[CDCLocator](https://github.com/VagishHemmige/CDCLocator) and
[CDCAtlas](https://github.com/VagishHemmige/CDCAtlas). It is for R packages;
for R analysis projects, see
[r-analysis-workflow](https://github.com/VagishHemmige/r-analysis-workflow).

## Skills

| Skill | Use it to |
|---|---|
| `initialize-package` | Create a package to the conventions, or add them to a package that has none |
| `sync-package` | Compare a package with the shared files and decide, for each difference, whether the package is behind, ahead (an improvement to carry to the plugin), or needs a package-specific region |
| `review-package` | Review a PR, issue or whole package with the package's own review files, posted in the form the review gate counts |
| `release-package` | Prepare a release: sync check, NEWS, version, checks, GitHub release, back to development |

## How the shared files work

Each package keeps its own copy of every shared file; the plugin holds the
canonical version in `plugin/assets/package/`. A file is shared whole
(`exact`, with marked package-specific regions), by a named block inside a
package-owned file (`block`: AGENTS.md's working conventions, REVIEWING.md's
review core), by required lines (`lines`: `.Rbuildignore`, `.gitignore`), or
only as a starting point (`template`). `plugin/assets/scripts/canonical.json`
lists them; `sync_check.py` compares a package with them. See
[sharing.md](plugin/references/sharing.md), and
[conventions.md](plugin/references/conventions.md) for where each convention
came from and the decisions still open.

## Install

- **Claude Code:** `claude plugin install r-package-workflow --marketplace VagishHemmige/r-package-workflow`
- **Claude** (web, desktop, Cowork): Customize → Plugins → Add → Add marketplace → Add from a repository, `VagishHemmige/r-package-workflow`.
- **Codex:** `codex plugin marketplace add VagishHemmige/r-package-workflow`, then `codex plugin add r-package-workflow@r-package-workflow`.
- **Gemini CLI:** clone this repository and run `gemini extensions install ./plugin` (or `gemini extensions link ./plugin`).
- **ChatGPT:** Plugin Creator, pointed at this repository.

None of these routes has been tested with this plugin yet. The same routes
work for [figure-design](https://github.com/VagishHemmige/figure-design).

## Layout

| Path | What it is |
|---|---|
| `plugin/` | The plugin, the only folder an install copies: four skills, shared `references/` and `assets/`, and a manifest for each app (`plugin.json`, `.codex-plugin/plugin.json`, `.claude-plugin/plugin.json`, `gemini-extension.json`) |
| `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json` | Marketplace files pointing Claude and Codex at `plugin/` |
| `build_skills.py` | Copies the shared files each skill uses into the skill's folder, since ChatGPT packages only a skill's own folder. Edit `plugin/references/` and `plugin/assets/`, never the copies |
| `check_links.py` | Checks links, manifests and that the copies are current |
| `.github/` | Plugin CI: manifest versions, links and copies, and tests of `sync_check.py` |

After changing a `SKILL.md`, `references/` or `assets/`, run
`python3 build_skills.py` and commit the copies. When the version changes,
change it in all four manifests.

## License

MIT; see [LICENSE](LICENSE).
