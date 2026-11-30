#!/usr/bin/env python3
"""Compare an R package with r-package-workflow's shared files, or create them.

    python3 sync_check.py PACKAGE_DIR                report drift (Markdown)
    python3 sync_check.py PACKAGE_DIR --json         the same, as JSON
    python3 sync_check.py PACKAGE_DIR --create OUT   write every shared file the
                                                     package lacks into OUT,
                                                     rendered for the package

canonical.json (next to this script) lists the shared files and how each is
compared; their sources are in ../package/. Placeholders are replaced by name
only ({{Package}}, {{pkg}}, {{PKG}}, {{owner}}, {{default_branch}},
{{date}}), so GitHub's own ${{ ... }} expressions are never touched.

The package directory is only read. --create writes only under OUT, so the
person reviewing can compare and copy. No R, network or third-party Python
package is needed.

Values come from DESCRIPTION (Package, and the owner in its URL field) and git
(the default branch, from origin/HEAD or the current branch). Override them
with --owner and --branch.
"""
import argparse, datetime, difflib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = os.path.normpath(os.path.join(HERE, "..", "package"))
PKG_BEGIN = "# >>> package-specific"
PKG_END = "# <<< package-specific"


def description(pkg_dir):
    path = os.path.join(pkg_dir, "DESCRIPTION")
    if not os.path.isfile(path):
        sys.exit(f"No DESCRIPTION in {pkg_dir}: is this an R package?")
    fields, key = {}, None
    for line in open(path, encoding="utf-8"):
        if line[:1] in " \t" and key:
            fields[key] += " " + line.strip()
        elif ":" in line:
            key, _, val = line.partition(":")
            key = key.strip()
            fields[key] = val.strip()
    return fields


def git(pkg_dir, *args):
    try:
        return subprocess.run(["git", "-C", pkg_dir, *args], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def values(pkg_dir, owner=None, branch=None):
    desc = description(pkg_dir)
    name = desc["Package"]
    if not owner:
        m = re.search(r"github\.com/([^/\s,]+)/", desc.get("URL", "") + " " + desc.get("BugReports", ""))
        owner = m.group(1) if m else "OWNER"
    if not branch:
        head = git(pkg_dir, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        branch = head.split("/", 1)[1] if "/" in head else git(pkg_dir, "symbolic-ref", "--short", "HEAD") or "main"
    return {"Package": name, "pkg": name.lower(), "PKG": name.upper(), "owner": owner,
            "default_branch": branch, "date": datetime.date.today().isoformat()}


def render(text, vals):
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def mask_package_specific(text):
    """Replace each package-specific region with one marker line, so it isn't compared."""
    out, skipping = [], False
    for line in text.splitlines():
        if line.startswith(PKG_BEGIN):
            skipping = True
            out.append(PKG_BEGIN + " ... (not compared)")
        elif line.startswith(PKG_END):
            skipping = False
        elif not skipping:
            out.append(line)
    return out


def block(text, name, legacy=None):
    """The lines inside a shared block, after its opening comment. None if absent."""
    lines = text.splitlines()
    begin = f"<!-- >>> shared: {name}"
    end = f"<!-- <<< shared: {name} -->"
    starts = [i for i, l in enumerate(lines) if l.startswith(begin)]
    if starts:
        i = starts[0]
        while i < len(lines) and "-->" not in lines[i]:
            i += 1
        try:
            j = lines.index(end, i)
        except ValueError:
            return None, "opening marker without closing marker"
        return [l for l in lines[i + 1:j]], "marked"
    if legacy and legacy["start"] in lines and legacy["end"] in lines:
        i, j = lines.index(legacy["start"]), lines.index(legacy["end"])
        return lines[i:j], "legacy markers"
    return None, "no shared block"


def strip_blank_ends(lines):
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def check(pkg_dir, vals, manifest):
    results = []
    for f in manifest["files"]:
        src = os.path.join(SOURCES, f.get("source", f["path"]))
        canon = render(open(src, encoding="utf-8").read(), vals)
        target = os.path.join(pkg_dir, f["path"])
        r = {"path": f["path"], "mode": f["mode"], "group": f["group"]}
        if not os.path.isfile(target):
            r["status"] = "missing"
            results.append(r)
            continue
        have = open(target, encoding="utf-8").read()
        mode = f["mode"]
        if mode == "template":
            r["status"] = "present (package-owned)"
        elif mode == "lines":
            have_lines = {l.strip() for l in have.splitlines()}
            missing = [l for l in canon.splitlines() if l.strip() and l.strip() not in have_lines]
            r["status"] = "missing lines" if missing else "in sync"
            if missing:
                r["missing_lines"] = missing
        else:
            if mode == "exact":
                a, b = mask_package_specific(have), mask_package_specific(canon)
                note = None
            else:
                b, _ = block(canon, f["block"])
                a, note = block(have, f["block"], f.get("legacy"))
                if a is None:
                    r["status"] = note
                    results.append(r)
                    continue
                a, b = strip_blank_ends(a), strip_blank_ends(b)
            if a == b:
                r["status"] = "in sync" + (f" ({note})" if note and note != "marked" else "")
            else:
                r["status"] = "differs" + (f" ({note})" if note and note != "marked" else "")
                r["diff"] = "\n".join(difflib.unified_diff(
                    a, b, f"package/{f['path']}", f"plugin/{f['path']}", lineterm="", n=2))
                r["package_only_lines"] = sum(1 for l in r["diff"].splitlines() if l.startswith("-") and not l.startswith("---"))
                r["plugin_only_lines"] = sum(1 for l in r["diff"].splitlines() if l.startswith("+") and not l.startswith("+++"))
        results.append(r)
    return results


def report(pkg_dir, vals, results):
    out = [f"# Sync report: {vals['Package']}", "",
           f"Package at `{pkg_dir}`, git {git(pkg_dir, 'rev-parse', '--short', 'HEAD') or 'unknown'}; "
           f"owner `{vals['owner']}`, default branch `{vals['default_branch']}`.", "",
           "| File | Mode | Status |", "|---|---|---|"]
    for r in results:
        extra = ""
        if "diff" in r:
            extra = f": {r['package_only_lines']} lines only in the package, {r['plugin_only_lines']} only in the plugin"
        if "missing_lines" in r:
            extra = ": " + ", ".join(f"`{l}`" for l in r["missing_lines"])
        out.append(f"| `{r['path']}` | {r['mode']} | {r['status']}{extra} |")
    diffs = [r for r in results if "diff" in r]
    if diffs:
        out += ["", "## Differences", "",
                "`-` lines are in the package only, `+` lines in the plugin only. "
                "Decide for each whether the package is behind (bring the plugin's version in) "
                "or ahead (carry the package's change into the plugin)."]
        for r in diffs:
            out += ["", f"### `{r['path']}`", "", "```diff", r["diff"], "```"]
    return "\n".join(out) + "\n"


def create(pkg_dir, vals, manifest, out_dir):
    made = []
    for f in manifest["files"]:
        if os.path.exists(os.path.join(pkg_dir, f["path"])):
            continue
        src = os.path.join(SOURCES, f.get("source", f["path"]))
        dest = os.path.join(out_dir, f["path"])
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(render(open(src, encoding="utf-8").read(), vals))
        made.append(f["path"])
    return made


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("package")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--create", metavar="OUT")
    ap.add_argument("--owner")
    ap.add_argument("--branch")
    a = ap.parse_args()
    pkg_dir = os.path.abspath(a.package)
    manifest = json.load(open(os.path.join(HERE, "canonical.json"), encoding="utf-8"))
    vals = values(pkg_dir, a.owner, a.branch)
    if a.create:
        made = create(pkg_dir, vals, manifest, os.path.abspath(a.create))
        print(f"Wrote {len(made)} files under {a.create}:")
        print("\n".join("  " + m for m in made) or "  (none: the package has every shared file)")
        return
    results = check(pkg_dir, vals, manifest)
    if a.json:
        json.dump({"values": vals, "results": results}, sys.stdout, indent=2)
        print()
    else:
        sys.stdout.write(report(pkg_dir, vals, results))


if __name__ == "__main__":
    main()
