"""Generate the site's CI reference and package status pages before rendering.

Run it before `quarto render site` (both workflows do, as a separate step,
because Quarto resolves includes before any pre-render script). It writes
Markdown into site/_generated/, which the pages include:

- ci-workflows.md: one section per shared workflow, from the 'ci' entries of
  plugin/assets/scripts/canonical.json, so the page can't disagree with what
  the plugin ships.
- package-status.md: for each package in packages/packages.json, the result
  of sync_check.py against its default branch, with its draft profile if it
  hasn't adopted yet, and the review statuses its gate sets compared with its
  ruleset. Needs git and network access, and gh for the rulesets; anything
  unavailable is reported on the page as not checked, never as passing.

Set PACKAGES_DIR to a folder holding clones named after each package (lower
case) to skip cloning. Standard library only.
"""
import datetime, json, os, pathlib, subprocess, sys, tempfile

SITE = pathlib.Path(__file__).resolve().parents[1]
ROOT = SITE.parent
OUT = SITE / "_generated"
SCRIPTS = ROOT / "plugin" / "assets" / "scripts"
SYNC = SCRIPTS / "sync_check.py"
GOOD = {"in sync", "package's own", "exception", "not used (new packages only)"}


def ci_page(manifest):
    lines = [f"*Generated from the plugin's shared workflows, release {manifest['release']}.*", ""]
    rows = ["| Workflow | Check names it publishes | Blocks a merge? |", "|---|---|---|"]
    for e in manifest["files"]:
        if "ci" not in e:
            continue
        c = e["ci"]
        name = e["path"].rsplit("/", 1)[-1]
        when = ""
        if e.get("when"):
            when = " Only in packages whose profile sets " + ", ".join(f"`{k}: {v}`" for k, v in e["when"].items()) + "."
        checks = ", ".join(f"`{x}`" for x in c["checks"]) or "none"
        rows.append(f"| [{name}](#{name.replace('.', '')}) | {checks} | only if the ruleset requires them |"
                    if c["checks"] else f"| [{name}](#{name.replace('.', '')}) | none | no |")
        lines += [f"## {name} {{#{name.replace('.', '')}}}", "",
                  f"- **Starts on:** {c['starts']}",
                  f"- **Does:** {c['does']}",
                  f"- **Fails when:** {c['fails_when']}",
                  f"- **Publishes:** {checks}",
                  f"- **Permissions:** {c['permissions']}"]
        lines += [f"- **Needs:** {n}" for n in c["needs"]]
        if when:
            lines.append(f"- **Applies to:**{when}")
        lines += [f"- **Source:** [{e['path']}](https://github.com/VagishHemmige/r-package-workflow/blob/main/plugin/assets/package/{e['path']})", ""]
    return "\n".join(rows + [""] + lines)


def clone(repo, branch, dest):
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", branch,
                    f"https://github.com/{repo}", str(dest)], check=True, timeout=600)


def status_page(manifest, members):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    summary = ["| Package | Commit | Adopted release | Shared files in sync | Needing attention | Review statuses: gate sets / ruleset requires |",
               "|---|---|---|---|---|---|"]
    detail = []
    with tempfile.TemporaryDirectory() as tmp:
        for m in members:
            name, repo, branch = m["name"], m["repo"], m["branch"]
            local = os.environ.get("PACKAGES_DIR")
            pkg = pathlib.Path(local) / name.lower() if local else pathlib.Path(tmp) / name
            try:
                if not local:
                    clone(repo, branch, pkg)
                args = [sys.executable, str(SYNC), str(pkg), "--json", "--github", "--branch", branch]
                own = pkg / manifest["profile_path"]
                draft = ROOT / "packages" / f"{name}.json"
                if not own.exists() and draft.exists():
                    args += ["--profile", str(draft)]
                res = json.loads(subprocess.run(args, capture_output=True, text=True, check=True, timeout=300).stdout)
                commit = subprocess.run(["git", "-C", str(pkg), "rev-parse", "--short", "HEAD"],
                                        capture_output=True, text=True).stdout.strip()
            except Exception as e:  # report, never pretend
                summary.append(f"| [{name}](https://github.com/{repo}) | not checked | | | | |")
                detail += [f"## {name}", "", f"Not checked: {type(e).__name__}.", ""]
                continue
            results = res["results"]
            ok = sum(r["status"] in GOOD for r in results)
            bad = [r for r in results if r["status"] not in GOOD]
            gh = res.get("github") or {}
            if gh.get("required") is None:
                gates = f"{', '.join(s.split()[0] for s in gh.get('emitted', [])) or 'none'} / not checked"
            else:
                gates = (f"{', '.join(s.split()[0] for s in gh['emitted']) or 'none'} / "
                         f"{', '.join(s.split()[0] for s in gh['required'] if s.endswith(' review')) or 'none'}")
            if not (pkg / manifest["profile_path"]).exists():
                adopted = "draft profile"
            else:
                prof = json.loads((pkg / manifest["profile_path"]).read_text())
                adopted = prof.get("release") or "none yet"
                if prof.get("partial"):
                    adopted += f" (partly {prof['partial']['release']})"
            summary.append(f"| [{name}](#{name.lower()}) | [`{commit}`](https://github.com/{repo}/commit/{commit}) | "
                           f"{adopted} | {ok} of {len(results)} | {len(bad)} | {gates} |")
            detail += [f"## {name} {{#{name.lower()}}}", ""]
            if bad:
                detail += ["| File | Status |", "|---|---|"]
                detail += [f"| `{r['label']}` | {r['status']} |" for r in bad]
            else:
                detail.append("Every shared file is in sync.")
            if gh.get("problems"):
                detail += ["", "Merge requirements:", ""] + [f"- {p}" for p in gh["problems"]]
            if gh.get("unrequired_checks"):
                detail += ["", "Not required by the ruleset, so a failure doesn't block a merge: "
                           + ", ".join(f"`{c}`" for c in gh["unrequired_checks"]) + "."]
            if gh.get("error"):
                detail += ["", f"Ruleset not checked: {gh['error']}"]
            detail.append("")
    head = [f"*Checked {now} against each package's default branch, with plugin release {manifest['release']}. "
            "The site is rebuilt weekly and on every change to the plugin.*", ""]
    return "\n".join(head + summary + [""] + detail)


BLOB = "https://github.com/VagishHemmige/r-package-workflow/blob/main/plugin/"
TREE = "https://github.com/VagishHemmige/r-package-workflow/tree/main/plugin/"


def reference_page(name):
    """A plugin reference page, without its title, with links pointing at GitHub."""
    import re
    text = (ROOT / "plugin" / "references" / name).read_text(encoding="utf-8")
    text = re.sub(r"\A# .*\n+", "", text)

    def fix(m):
        target = m.group(1)
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            return m.group(0)
        path = os.path.normpath(os.path.join("references", target)).replace(os.sep, "/")
        return f"]({(TREE if target.endswith('/') else BLOB) + path})"
    return re.sub(r"\]\(([^)\s]+)\)", fix, text)


def main():
    OUT.mkdir(exist_ok=True)
    for name in ("conventions.md", "sharing.md"):
        (OUT / ("ref-" + name)).write_text(reference_page(name), encoding="utf-8")
    # ci.md: the troubleshooting section gets its own page
    ci = reference_page("ci.md")
    head, _, rest = ci.partition("## Why is this PR waiting?\n")
    waiting, sep, tail = rest.partition("\n## ")
    (OUT / "ref-ci.md").write_text(head + (sep.lstrip("\n") + tail if sep else ""), encoding="utf-8")
    (OUT / "ref-ci-waiting.md").write_text(waiting.strip() + "\n", encoding="utf-8")
    manifest = json.loads((SCRIPTS / "canonical.json").read_text(encoding="utf-8"))
    (OUT / "ci-workflows.md").write_text(ci_page(manifest), encoding="utf-8")
    members = json.loads((ROOT / "packages" / "packages.json").read_text(encoding="utf-8"))["packages"]
    if os.environ.get("SKIP_PACKAGE_STATUS"):
        page = "*Package status was not checked in this build.*\n"
    else:
        page = status_page(manifest, members)
    (OUT / "package-status.md").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
