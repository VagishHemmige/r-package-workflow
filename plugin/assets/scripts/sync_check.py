#!/usr/bin/env python3
"""Compare an R package with r-package-workflow's shared files.

    python3 sync_check.py PACKAGE                     report (Markdown)
    python3 sync_check.py PACKAGE --json              the same, as JSON
    python3 sync_check.py PACKAGE --strict            exit 1 unless every shared
                                                      file is in sync, behind, or
                                                      a declared exception
    python3 sync_check.py PACKAGE --github            add a read-only check of the
                                                      default branch's ruleset
                                                      (needs gh; SYNC_CHECK_GH, a
                                                      JSON list, replaces it).
                                                      With --strict, an unreadable
                                                      ruleset fails.
    python3 sync_check.py PACKAGE --create OUT        write the shared files the
                                                      package lacks into OUT, and
                                                      its ignore files with any
                                                      missing lines added
                                                      (--new: also the templates)
    python3 sync_check.py PACKAGE --profile P.json    use a profile kept elsewhere
                                                      (a draft, before adoption)
    python3 sync_check.py PACKAGE --record OUT.json   write a profile recording
                                                      what is adopted; the release
                                                      only once nothing is
                                                      outstanding (behind counts)
          --record OUT.json --renew PATH              also re-approve PATH's
                                                      exception at its current
                                                      texts, after reviewing it

The package is only read; output goes to stdout or to the paths named.

Each package can keep a profile at .github/r-package-workflow.json:

    {"release": "0.2.0",
     "values": {"formatter": "air", "live_env": "CDC_LOCATOR_LIVE_TESTS", ...},
     "adopted": {"PR_REVIEW.md": "<sha256>", ...},
     "exceptions": [{"path": "...", "reason": "...", "decision": "<link>"}]}

"values" fill the package-specific parts of the shared files (canonical.json
lists them and their defaults). "adopted" records, for each shared file or
block, a hash of the plugin's text at the release the package adopted. With
it the check can tell a package that is behind (unchanged since adoption,
while the plugin moved on) from one that is ahead (changed locally, while the
plugin did not), and both changing (a conflict to settle by hand).
"exceptions" are local differences the maintainer has accepted, each pinned
by --record to the two texts it approves (or, for an ignore file, a list of
"declined_lines"); if either text changes, the exception needs review again.

Standard library only. Placeholders are replaced by exact name, so GitHub's
${{ ... }} expressions are never touched.
"""
import argparse, datetime, difflib, hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = os.path.normpath(os.path.join(HERE, "..", "package"))


# ---- inputs -----------------------------------------------------------------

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


def load_profile(pkg_dir, manifest):
    path = os.path.join(pkg_dir, manifest["profile_path"])
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def values(pkg_dir, manifest, profile, owner=None, branch=None):
    desc = description(pkg_dir)
    name = desc["Package"]
    if not owner:
        m = re.search(r"github\.com/([^/\s,]+)/", desc.get("URL", "") + " " + desc.get("BugReports", ""))
        owner = m.group(1) if m else "OWNER"
    if not branch:
        head = git(pkg_dir, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        branch = head.split("/", 1)[1] if "/" in head else (git(pkg_dir, "symbolic-ref", "--short", "HEAD") or "main")
    vals = {"Package": name, "pkg": name.lower(), "PKG": name.upper(), "owner": owner,
            "repo": name, "default_branch": branch, "date": datetime.date.today().isoformat()}
    m = re.search(r"github\.com/[^/\s,]+/([^/\s,]+)", desc.get("URL", ""))
    if m:
        vals["repo"] = m.group(1).removesuffix(".git")
    merged = dict(manifest["defaults"])
    merged.update((profile or {}).get("values", {}))
    for k, v in merged.items():
        vals[k] = v
    for _ in range(3):  # values may refer to other values, e.g. {{live_env}}
        for k, v in list(vals.items()):
            if isinstance(v, str):
                vals[k] = render(v, vals)
    return vals


def render(text, vals):
    for k, v in vals.items():
        if isinstance(v, str):
            text = text.replace("{{" + k + "}}", v)
    return text


def applies(entry, vals):
    return all(vals.get(k) == v for k, v in entry.get("when", {}).items())


# ---- comparing ----------------------------------------------------------------

def normalize(lines):
    lines = [l.rstrip() for l in lines]
    while lines and not lines[0]:
        lines = lines[1:]
    while lines and not lines[-1]:
        lines = lines[:-1]
    return lines


def digest(lines):
    return hashlib.sha256("\n".join(normalize(lines)).encode("utf-8")).hexdigest()


def block(text, start, end):
    """Lines after the start marker comment, up to the end marker; None if absent."""
    lines = text.splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith(start)]
    if not starts:
        return None
    i = starts[0]
    while i < len(lines) and "-->" not in lines[i]:
        i += 1
    ends = [j for j in range(i + 1, len(lines)) if lines[j].strip() == end]
    if not ends:
        return None
    return lines[i + 1:ends[0]]


def unit_key(entry):
    return entry["path"] if entry["mode"] != "lines" else entry["path"] + "#" + entry.get("source", "")


def compare(pkg_dir, vals, manifest, profile):
    adopted = (profile or {}).get("adopted", {})
    exceptions = {e["path"]: e for e in (profile or {}).get("exceptions", [])}
    results = []
    for entry in manifest["files"]:
        if not applies(entry, vals):
            continue
        src = os.path.join(SOURCES, entry.get("source", entry["path"]))
        canon_text = render(open(src, encoding="utf-8").read(), vals)
        target = os.path.join(pkg_dir, entry["path"])
        r = {"path": entry["path"], "mode": entry["mode"], "group": entry["group"], "key": unit_key(entry),
             "label": entry["path"] + (f" ({entry['source'].split('.')[0].split('-', 1)[1]} lines)"
                                       if entry["mode"] == "lines" and "-" in entry.get("source", "") else "")}
        results.append(r)
        exc = exceptions.get(entry["path"])
        if entry["mode"] == "template":
            # Templates start a new package; an existing package keeps its own
            # (CDCLocator's guard is helper-locator.R), so a missing one is fine.
            r["status"] = "package's own" if os.path.isfile(target) else "not used (new packages only)"
            continue
        if not os.path.isfile(target):
            r["status"] = "missing"
            continue
        have_text = open(target, encoding="utf-8").read()
        if entry["mode"] == "lines":
            have = {l.strip() for l in have_text.splitlines()}
            missing = [l.strip() for l in canon_text.splitlines() if l.strip() and l.strip() not in have]
            declined = set((exc or {}).get("declined_lines", []))
            undeclined = [l for l in missing if l not in declined]
            if undeclined:
                r["status"], r["missing_lines"] = "missing lines", undeclined
            elif missing:
                r["status"], r["exception"] = "exception", exc
            else:
                r["status"] = "in sync"
            continue
        if entry["mode"] == "block":
            canon = block(canon_text, entry["start"], entry["end"])
            local = block(have_text, entry["start"], entry["end"])
            if local is None:
                r["status"] = "no shared section"
                continue
        else:
            canon, local = canon_text.splitlines(), have_text.splitlines()
        canon, local = normalize(canon), normalize(local)
        r["plugin_hash"], r["package_hash"] = digest(canon), digest(local)
        base = adopted.get(r["key"])
        if local == canon:
            r["status"] = "in sync"
        else:
            r["diff"] = "\n".join(difflib.unified_diff(
                local, canon, f"package/{entry['path']}", f"plugin/{entry['path']}", lineterm="", n=2))
            if exc is not None:
                # An exception approves one specific pair of texts. If either
                # side changes, the maintainer reviews it again.
                r["exception"] = exc
                if "package_hash" not in exc or "plugin_hash" not in exc:
                    r["status"] = "exception (not pinned)"
                elif exc["package_hash"] == r["package_hash"] and exc["plugin_hash"] == r["plugin_hash"]:
                    r["status"] = "exception"
                else:
                    r["status"] = "exception outdated"
            elif base is None:
                r["status"] = "differs (not adopted)"
            elif base == r["package_hash"]:
                r["status"] = "behind"
            elif base == r["plugin_hash"]:
                r["status"] = "ahead"
            else:
                r["status"] = "conflict"
    return results


# ---- GitHub settings (read-only) ----------------------------------------------

def manifest_ci():
    with open(os.path.join(HERE, "canonical.json"), encoding="utf-8") as fh:
        m = json.load(fh)
    return [e["ci"]["checks"] for e in m["files"] if "ci" in e and e["path"].endswith(("R-CMD-check.yaml", "document-check.yaml"))]


def emitted_statuses(pkg_dir):
    path = os.path.join(pkg_dir, ".github", "workflows", "chatgpt-review-gate.yaml")
    if not os.path.isfile(path):
        return []
    # Comment lines can name statuses the script doesn't set; skip them.
    code = "\n".join(l for l in open(path, encoding="utf-8").read().splitlines()
                     if not l.lstrip().startswith(("#", "//")))
    found = re.findall(r'"([A-Za-z]+ review)"', code)
    return sorted(set(found), key=found.index)


def ruleset_check(pkg_dir, vals):
    """What the gate emits, what the profile expects, and what the ruleset requires."""
    # "emitted" is a scan of the gate's script, not statuses observed on a PR.
    out = {"expected": vals["review_gate"], "emitted": emitted_statuses(pkg_dir)}
    gh = json.loads(os.environ["SYNC_CHECK_GH"]) if os.environ.get("SYNC_CHECK_GH") else ["gh"]
    try:
        raw = subprocess.run(
            gh + ["api", f"repos/{vals['owner']}/{vals['repo']}/rules/branches/{vals['default_branch']}"],
            capture_output=True, text=True, check=True).stdout
        rules = json.loads(raw)
        if not isinstance(rules, list):
            raise ValueError("unexpected response")
        out["required"] = [c["context"] for r in rules if r.get("type") == "required_status_checks"
                           for c in ((r.get("parameters") or {}).get("required_status_checks") or [])]
        out["requires_pull_request"] = any(r.get("type") == "pull_request" for r in rules)
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        out["required"] = None
        out["error"] = "could not read the ruleset: " + (getattr(e, "stderr", "") or str(e)).strip()[:200]
        return out
    problems = []
    for s in out["expected"]:
        if s not in out["emitted"]:
            problems.append(f"the gate does not emit '{s}'")
        if s not in out["required"]:
            problems.append(f"the ruleset does not require '{s}', so nothing waits for it")
    for s in out["required"]:
        if s.endswith(" review") and s not in out["emitted"]:
            problems.append(f"the ruleset requires '{s}', which the gate never sets: every PR would wait forever")
    if not out["requires_pull_request"]:
        problems.append("the ruleset does not require a pull request before merging")
    out["problems"] = problems
    ci = [c for e in manifest_ci() for c in e]
    out["unrequired_checks"] = [c for c in ci if c not in out["required"]]
    return out


# ---- output -------------------------------------------------------------------

FAILING = {"missing", "missing lines", "no shared section", "differs (not adopted)", "ahead", "conflict",
           "exception (not pinned)", "exception outdated"}


def report(pkg_dir, vals, manifest, profile, results, gh):
    commit = git(pkg_dir, "rev-parse", "--short", "HEAD") or "unknown"
    rel = (profile or {}).get("release") or "none recorded"
    if (profile or {}).get("partial"):
        rel += f" (partly adopted {profile['partial']['release']}: {len(profile['partial']['outstanding'])} files outstanding)"
    out = [f"# Sync report: {vals['Package']}", "",
           f"Package at commit `{commit}`; plugin release {manifest['release']}; "
           f"release the package adopted: {rel}. Owner `{vals['owner']}`, default branch "
           f"`{vals['default_branch']}`." + ("" if profile else
           " No profile (.github/r-package-workflow.json), so defaults fill the package-specific values."), "",
           "| File | Status | Detail |", "|---|---|---|"]
    for r in results:
        detail = ""
        if "diff" in r:
            minus = sum(1 for l in r["diff"].splitlines() if l.startswith("-") and not l.startswith("---"))
            plus = sum(1 for l in r["diff"].splitlines() if l.startswith("+") and not l.startswith("+++"))
            detail = f"{minus} lines only in the package, {plus} only in the plugin"
        if "missing_lines" in r:
            detail = ", ".join(f"`{l}`" for l in r["missing_lines"])
        if "exception" in r:
            detail = r["exception"].get("reason", "") + (f" ({r['exception']['decision']})" if r["exception"].get("decision") else "")
        out.append(f"| `{r['label']}` | {r['status']} | {detail} |")
    if gh:
        out += ["", "## Merge requirements on GitHub", ""]
        if gh.get("required") is None:
            out.append(f"Not checked: {gh['error']}")
        else:
            out += [f"- Expected review statuses: {', '.join(gh['expected']) or 'none'}",
                    f"- Set by this package's gate, read from its script (not observed on a PR): {', '.join(gh['emitted']) or 'none'}",
                    f"- Required by the `{vals['default_branch']}` ruleset: {', '.join(gh['required']) or 'none'}"]
            out += [f"- **Problem:** {p}" for p in gh["problems"]] or ["- No problems found."]
            if gh["unrequired_checks"]:
                out.append("- Not required, so a failing check doesn't block a merge (the maintainer's choice): "
                           + ", ".join(f"`{c}`" for c in gh["unrequired_checks"]))
    diffs = [r for r in results if "diff" in r]
    if diffs:
        out += ["", "## Differences", "",
                "`-` lines are only in the package, `+` lines only in the plugin. **behind**: the package "
                "hasn't changed since it adopted the plugin's text, and the plugin has moved on. **ahead**: "
                "the package changed it and the plugin hasn't; carry it to the plugin or record an exception. "
                "**conflict**: both changed. **not adopted**: no record of what the package adopted, so the "
                "direction needs the file's history."]
        for r in diffs:
            out += ["", f"### `{r['path']}` ({r['status']})", "", "```diff", r["diff"], "```"]
    return "\n".join(out) + "\n"


def create(pkg_dir, vals, manifest, out_dir, new_package=False, profile=None):
    """Write missing shared files into out_dir. For .Rbuildignore and .gitignore,
    write the package's file with the missing lines added, except lines the
    profile declines. Templates only for a new package."""
    declined = {}
    for exc in (profile or {}).get("exceptions", []):
        declined.setdefault(exc.get("path"), set()).update(l.strip() for l in exc.get("declined_lines", []))
    made = []
    for entry in manifest["files"]:
        if not applies(entry, vals) or (entry["mode"] == "template" and not new_package):
            continue
        src = os.path.join(SOURCES, entry.get("source", entry["path"]))
        dest = os.path.join(out_dir, entry["path"])
        existing = os.path.join(pkg_dir, entry["path"])
        if entry["mode"] == "lines":
            base = dest if entry["path"] in made else existing
            text = open(base, encoding="utf-8").read() if os.path.isfile(base) else ""
            have = {l.strip() for l in text.splitlines()}
            skip = declined.get(entry["path"], set())
            add = [l for l in render(open(src, encoding="utf-8").read(), vals).splitlines()
                   if l.strip() and l.strip() not in have and l.strip() not in skip]
            if not add and os.path.isfile(base):
                continue  # nothing to add: don't stage an unchanged file
            if text and not text.endswith("\n"):
                text += "\n"
            os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
            with open(dest, "w", encoding="utf-8") as fh:
                fh.write(text + "".join(l + "\n" for l in add))
            if entry["path"] not in made:
                made.append(entry["path"])
            continue
        if os.path.exists(existing):
            continue
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(render(open(os.path.join(SOURCES, entry.get("source", entry["path"])), encoding="utf-8").read(), vals))
        made.append(entry["path"])
    return made


DONE = {"in sync", "package's own", "not used (new packages only)", "exception"}


def record(manifest, profile, results, dest, renew=()):
    """Record what the package has adopted.

    The release is recorded only when every shared file is in sync or a current
    exception: a file still "behind" means this release isn't applied yet, so
    the profile keeps the last completed release and lists this one as partial.
    A new exception is pinned to the texts it approves. An exception already
    pinned keeps its hashes; it is renewed only when named in `renew`, after
    the maintainer has reviewed its diff."""
    prof = json.loads(json.dumps(profile or {}))
    adopted = dict(prof.get("adopted", {}))
    for r in results:
        if r["status"] == "in sync" and "plugin_hash" in r:
            adopted[r["key"]] = r["plugin_hash"]
    by_path = {r["path"]: r for r in results if "plugin_hash" in r}
    for exc in prof.get("exceptions", []):
        r = by_path.get(exc.get("path"))
        pinned = "package_hash" in exc and "plugin_hash" in exc
        if r and (not pinned or exc.get("path") in renew):
            exc["package_hash"], exc["plugin_hash"] = r["package_hash"], r["plugin_hash"]
            r["status"] = "exception"
    unknown = set(renew) - {e.get("path") for e in prof.get("exceptions", [])}
    if unknown:
        sys.exit(f"--renew names no exception in the profile: {', '.join(sorted(unknown))}")
    outstanding = sorted({r["path"] for r in results if r["status"] not in DONE})
    if outstanding:
        prof["partial"] = {"release": manifest["release"], "outstanding": outstanding}
    else:
        prof["release"] = manifest["release"]
        prof.pop("partial", None)
    prof["adopted"] = dict(sorted(adopted.items()))
    prof.setdefault("values", {})
    prof.setdefault("exceptions", [])
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(prof, fh, indent=2)
        fh.write("\n")
    return len(adopted), outstanding


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("package")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--github", action="store_true")
    ap.add_argument("--create", metavar="OUT")
    ap.add_argument("--new", action="store_true", help="with --create: a new package, so add the templates too")
    ap.add_argument("--record", metavar="OUT_JSON")
    ap.add_argument("--renew", metavar="PATH", action="append", default=[],
                    help="with --record: re-approve this file's exception at its current texts (repeatable)")
    ap.add_argument("--profile", metavar="JSON", help="use this profile instead of the package's own")
    ap.add_argument("--owner")
    ap.add_argument("--branch")
    a = ap.parse_args()
    pkg_dir = os.path.abspath(a.package)
    with open(os.path.join(HERE, "canonical.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    if a.profile:
        with open(a.profile, encoding="utf-8") as fh:
            profile = json.load(fh)
    else:
        profile = load_profile(pkg_dir, manifest)
    paths = [e.get("path") for e in (profile or {}).get("exceptions", [])]
    dupes = sorted({p for p in paths if paths.count(p) > 1})
    if dupes:
        sys.exit("The profile has more than one exception for " + ", ".join(dupes) +
                 ". Keep one entry per file; for an ignore file, list every declined line in its one entry.")
    vals = values(pkg_dir, manifest, profile, a.owner, a.branch)
    if a.create:
        made = create(pkg_dir, vals, manifest, os.path.abspath(a.create), a.new, profile)
        print(f"Wrote {len(made)} files under {a.create}:")
        print("\n".join("  " + m for m in made) or "  (none: the package has every shared file)")
        return 0
    results = compare(pkg_dir, vals, manifest, profile)
    if a.record:
        n, outstanding = record(manifest, profile, results, a.record, a.renew)
        if outstanding:
            print(f"Wrote {a.record}: {n} files or sections recorded as adopted; release {manifest['release']} "
                  f"NOT recorded, {len(outstanding)} outstanding: {', '.join(outstanding)}.")
        else:
            print(f"Wrote {a.record}: release {manifest['release']} adopted; {n} files or sections recorded.")
        return 0
    gh = ruleset_check(pkg_dir, vals) if a.github else None
    if a.json:
        json.dump({"release": manifest["release"], "values": vals, "results": results, "github": gh}, sys.stdout, indent=2)
        print()
    else:
        sys.stdout.write(report(pkg_dir, vals, manifest, profile, results, gh))
    failing = [r for r in results if r["status"] in FAILING]
    unverified = bool(gh) and gh.get("required") is None
    if a.strict and (failing or unverified or (gh and gh.get("problems"))):
        print(f"\nStrict check failed: {len(failing)} file(s) need attention"
              + (f", {len(gh['problems'])} merge-requirement problem(s)" if gh and gh.get("problems") else "")
              + (", and the ruleset could not be read, so merge requirements are unverified" if unverified else "")
              + ".", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
