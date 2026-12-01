"""Tests for plugin/assets/scripts/sync_check.py, on throwaway packages.

Run from anywhere: python3 .github/scripts/test_sync_check.py
Standard library only; needs git. No network: the ruleset check runs against
a stand-in for gh, a Python script named through SYNC_CHECK_GH, so the tests
run on Windows too.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
ASSETS = ROOT / "plugin" / "assets"
PLACEHOLDERS = ["{{Package}}", "{{pkg}}", "{{PKG}}", "{{owner}}", "{{repo}}", "{{default_branch}}",
                "{{date}}", "{{live_env}}", "{{ci_note}}", "{{coverage_note}}", "{{coverage_script_note}}",
                "{{coverage_summary}}", "{{air_suggest_level}}", "{{air_suggest_fail_level}}"]
failures = []


def expect(cond, message):
    if not cond:
        failures.append(message)


class Plugin:
    """A private copy of plugin/assets, so tests can change the canonical files."""

    def __init__(self, tmp):
        self.dir = pathlib.Path(tmp) / "assets"
        shutil.copytree(ASSETS, self.dir)
        self.script = self.dir / "scripts" / "sync_check.py"

    def run(self, pkg, *args, env=None):
        return subprocess.run([sys.executable, str(self.script), str(pkg), *args],
                              capture_output=True, text=True, env=env)

    def statuses(self, pkg):
        out = self.run(pkg, "--json")
        assert out.returncode == 0, out.stderr
        return {r["label"]: r["status"] for r in json.loads(out.stdout)["results"]}


def make_package(tmp, name, profile):
    pkg = pathlib.Path(tmp) / name
    (pkg / ".github").mkdir(parents=True)
    (pkg / "DESCRIPTION").write_text(
        f"Package: {name}\nTitle: Demo\nVersion: 0.0.0.9000\n"
        f"URL: https://github.com/someone/{name}\n", encoding="utf-8")
    (pkg / ".github" / "r-package-workflow.json").write_text(json.dumps(profile), encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "trunk", str(pkg)], check=True)
    return pkg


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not in {path}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    plugin = Plugin(tmp)
    profile = {"values": {"formatter": "air", "live_env": "DEMO_ONLINE", "air_suggest_level": "error",
                          "air_suggest_fail_level": "error"}}
    pkg = make_package(tmp, "demoPkg", profile)

    # 1. A new package gets every shared file, rendered with its values.
    plugin.run(pkg, "--create", str(pkg), "--new")
    s = plugin.statuses(pkg)
    bad = {p: st for p, st in s.items() if st not in ("in sync", "package's own")}
    expect(not bad, f"fresh package not in sync: {bad}")
    expect(plugin.run(pkg, "--strict").returncode == 0, "strict check fails on a package in sync")
    for path in pkg.rglob("*"):
        if path.is_file() and ".git" not in path.parts:
            text = path.read_text(encoding="utf-8")
            left = [p for p in PLACEHOLDERS if p in text]
            expect(not left, f"{path.relative_to(pkg)} keeps placeholders {left}")
    gate = (pkg / ".github/workflows/chatgpt-review-gate.yaml").read_text(encoding="utf-8")
    expect("demopkg-automated-review" in gate, "gate marker not rendered")
    expect("required for trunk" in gate, "default branch not taken from git")
    expect("${{ github.event" in gate, "GitHub expressions were altered")
    expect("DEMO_ONLINE is not set" in (pkg / ".github/workflows/R-CMD-check.yaml").read_text(encoding="utf-8"),
           "live variable from the profile not used in R-CMD-check.yaml")
    expect('"DEMO_ONLINE"' in (pkg / "tests/testthat/helper-live.R").read_text(encoding="utf-8"),
           "live variable from the profile not used in helper-live.R")
    expect("level: error" in (pkg / ".github/workflows/format-suggest.yaml").read_text(encoding="utf-8"),
           "Air suggestion level from the profile not used")

    # 2. A package that formats on request doesn't get Air's files.
    plain = make_package(tmp, "plainPkg", {"values": {"formatter": "none"}})
    plugin.run(plain, "--create", str(plain), "--new")
    expect(not (plain / "air.toml").exists() and not (plain / ".github/workflows/format-suggest.yaml").exists(),
           "Air files created for a package with formatter none")
    expect("air.toml" not in " ".join(plugin.statuses(plain)), "Air files checked for a package with formatter none")

    # 3. Strict mode fails on a missing file; the plain report doesn't.
    (pkg / ".github/workflows/test-coverage.yaml").rename(pkg / "moved.yaml")
    expect(plugin.run(pkg).returncode == 0, "report mode should not fail")
    expect(plugin.run(pkg, "--strict").returncode == 1, "strict mode passes with a missing workflow")
    (pkg / "moved.yaml").rename(pkg / ".github/workflows/test-coverage.yaml")

    # 4. Recording adoption, then behind / ahead / conflict.
    prof_path = pkg / ".github" / "r-package-workflow.json"
    out = plugin.run(pkg, "--record", str(prof_path))
    expect(out.returncode == 0 and "PR_REVIEW.md" in json.loads(prof_path.read_text())["adopted"],
           "--record did not record PR_REVIEW.md")
    canon = plugin.dir / "package" / "PR_REVIEW.md"
    local = pkg / "PR_REVIEW.md"
    edit(canon, "## Tests to propose", "## Tests to propose (changed in the plugin)")
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "behind", "plugin change not reported as behind")
    expect(plugin.run(pkg, "--strict").returncode == 0, "behind alone should not fail strict mode")
    edit(canon, "## Tests to propose (changed in the plugin)", "## Tests to propose")
    edit(local, "## CI", "## CI (changed in the package)")
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "ahead", "package change not reported as ahead")
    expect(plugin.run(pkg, "--strict").returncode == 1, "ahead should fail strict mode")
    edit(canon, "## Tests to propose", "## Tests to propose (changed in the plugin)")
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "conflict", "both changing not reported as conflict")
    edit(canon, "## Tests to propose (changed in the plugin)", "## Tests to propose")

    # 5. An exception approves one pair of texts: pinned by --record, it passes;
    # a later change on either side needs review again.
    prof = json.loads(prof_path.read_text())
    prof["exceptions"] = [{"path": "PR_REVIEW.md", "reason": "testing", "decision": "https://example.org/1"}]
    prof_path.write_text(json.dumps(prof))
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "exception (not pinned)", "unpinned exception not reported")
    expect(plugin.run(pkg, "--strict").returncode == 1, "unpinned exception passes strict mode")
    plugin.run(pkg, "--record", str(prof_path))
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "exception", "pinned exception not reported")
    expect(plugin.run(pkg, "--strict").returncode == 0, "pinned exception fails strict mode")
    edit(local, "## Depth checklist", "## Depth checklist (a second, unapproved change)")
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "exception outdated", "a later local change hid behind the exception")
    expect(plugin.run(pkg, "--strict").returncode == 1, "outdated exception passes strict mode")
    edit(local, "## Depth checklist (a second, unapproved change)", "## Depth checklist")
    edit(canon, "## Tests to propose", "## Tests to propose (an upstream fix)")
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "exception outdated", "an upstream change hid behind the exception")
    edit(canon, "## Tests to propose (an upstream fix)", "## Tests to propose")
    edit(local, "## CI (changed in the package)", "## CI")
    prof = json.loads(prof_path.read_text())
    prof["exceptions"] = []
    prof_path.write_text(json.dumps(prof))

    # 5b. An ignore file can decline listed lines, and only those.
    gi = pkg / ".gitignore"
    edit(gi, ".env\n", "")
    expect(plugin.statuses(pkg)[".gitignore"] == "missing lines", "a removed required line not reported")
    prof["exceptions"] = [{"path": ".gitignore", "reason": "testing", "declined_lines": [".env"]}]
    prof_path.write_text(json.dumps(prof))
    expect(plugin.statuses(pkg)[".gitignore"] == "exception", "declined line not accepted")
    edit(gi, ".Renviron\n", "")
    expect(plugin.statuses(pkg)[".gitignore"] == "missing lines", "a line that wasn't declined was accepted")
    gi.write_text(gi.read_text() + ".Renviron\n.env\n")
    prof["exceptions"] = []
    prof_path.write_text(json.dumps(prof))

    # 6. Only the shared section of AGENTS.md is compared.
    agents = pkg / "AGENTS.md"
    edit(agents, "## Architecture\n", "## Architecture\n\n- `R/demo.R`: everything.\n")
    expect(plugin.statuses(pkg)["AGENTS.md"] == "in sync", "a package section of AGENTS.md counted as drift")
    edit(agents, "Write non-ASCII characters", "Write non-ASCII letters")
    expect(plugin.statuses(pkg)["AGENTS.md"] == "ahead", "an edit to the shared section was not reported")
    edit(agents, "Write non-ASCII letters", "Write non-ASCII characters")

    # 7. The ruleset check, against a stand-in for gh.
    def stand_in(rules):
        script = pathlib.Path(tmp) / "fake_gh.py"
        script.write_text("import sys\nsys.stdout.write(" + repr(json.dumps(rules)) + ")\n")
        return dict(os.environ, SYNC_CHECK_GH=json.dumps([sys.executable, str(script)]))
    all_three = [{"context": c} for c in ("ChatGPT review", "Gemini review", "Claude review")]
    env = stand_in([{"type": "pull_request", "parameters": {}},
                    {"type": "required_status_checks", "parameters": {"required_status_checks":
                        [{"context": "ChatGPT review"}, {"context": "Bard review"}]}}])
    gh = json.loads(plugin.run(pkg, "--json", "--github", env=env).stdout)["github"]
    problems = " | ".join(gh.get("problems", []))
    expect("does not require 'Gemini review'" in problems, f"missing required status not reported: {gh}")
    expect("'Bard review', which the gate never sets" in problems, f"impossible required status not reported: {gh}")
    expect(plugin.run(pkg, "--strict", "--github", env=env).returncode == 1, "ruleset problems should fail strict mode")
    good = stand_in([{"type": "pull_request", "parameters": {}},
                     {"type": "required_status_checks", "parameters": {"required_status_checks": all_three}}])
    expect(plugin.run(pkg, "--strict", "--github", env=good).returncode == 0, "a conforming ruleset fails strict mode")
    nulls = stand_in([{"type": "pull_request"}, {"type": "required_status_checks", "parameters": None}])
    gh = json.loads(plugin.run(pkg, "--json", "--github", env=nulls).stdout)["github"]
    expect(gh.get("required") == [], f"a ruleset with null parameters broke the check: {gh}")
    for label, broken in (("a missing gh", [str(pathlib.Path(tmp) / "no-such-command")]),
                          ("a refused read", [sys.executable, "-c", "import sys; sys.exit(1)"])):
        env = dict(os.environ, SYNC_CHECK_GH=json.dumps(broken))
        res = plugin.run(pkg, "--json", "--github", env=env)
        expect(json.loads(res.stdout)["github"]["required"] is None, f"{label} not reported as unverified")
        expect(plugin.run(pkg, "--github", env=env).returncode == 0, f"{label} fails report mode")
        expect(plugin.run(pkg, "--strict", "--github", env=env).returncode == 1, f"{label} passes strict mode")

    # 8. Status names in the gate's comments are not counted as set by it.
    gate_path = pkg / ".github/workflows/chatgpt-review-gate.yaml"
    gate_path.write_text('# Formerly set "Bard review".\non: push\n', encoding="utf-8")
    gh = json.loads(plugin.run(pkg, "--json", "--github", env=good).stdout)["github"]
    expect(gh["emitted"] == [], f"a status named only in a comment was counted: {gh['emitted']}")

    # 9. An existing package: its own live-test guard is fine, its ignore files
    # get only the missing lines, and partial adoption is labelled.
    old = make_package(tmp, "oldPkg", {"values": {"formatter": "none", "live_env": "OLD_LIVE"}})
    (old / "tests" / "testthat").mkdir(parents=True)
    (old / "tests/testthat/helper-old.R").write_text("skip_if_not_live <- function() NULL\n")
    (old / ".Rbuildignore").write_text("^data-raw$\n")
    s = plugin.statuses(old)
    expect(s["tests/testthat/helper-live.R"] == "not used (new packages only)",
           f"a second live-test guard was proposed: {s['tests/testthat/helper-live.R']}")
    out_dir = pathlib.Path(tmp) / "proposed"
    plugin.run(old, "--create", str(out_dir))
    expect(not (out_dir / "tests/testthat/helper-live.R").exists(), "--create wrote a guard into an existing package")
    rb = (out_dir / ".Rbuildignore").read_text()
    expect(rb.startswith("^data-raw$\n") and "^AGENTS\\.md$" in rb, f"ignore lines not merged: {rb!r}")
    prof_old = old / ".github" / "r-package-workflow.json"
    plugin.run(old, "--record", str(prof_old))
    rec = json.loads(prof_old.read_text())
    expect("release" not in rec and rec.get("partial", {}).get("release"),
           f"partial adoption recorded as a full release: {rec.get('release')}, {rec.get('partial')}")

    # 10. Recording a newer release while a file is still behind keeps the last
    # completed release and lists the new one as partial.
    # Versions read from the manifest, so this runs unchanged at every release.
    cj = plugin.dir / "scripts" / "canonical.json"
    base_rel = json.loads(cj.read_text())["release"]
    next_rel = base_rel + "-test-next"

    def set_release(rel):
        m = json.loads(cj.read_text())
        m["release"] = rel
        cj.write_text(json.dumps(m, indent=2))

    up = make_package(tmp, "upPkg", {"values": {"formatter": "none"}})
    plugin.run(up, "--create", str(up), "--new")
    prof_up = up / ".github" / "r-package-workflow.json"
    plugin.run(up, "--record", str(prof_up))
    first = json.loads(prof_up.read_text())
    expect(first.get("release") == base_rel and "partial" not in first, f"clean adoption not recorded: {first}")
    set_release(next_rel)
    edit(canon, "## Tests to propose", "## Tests to propose (new in the next release)")
    expect(plugin.statuses(up)["PR_REVIEW.md"] == "behind", "unapplied upgrade not reported as behind")
    plugin.run(up, "--record", str(prof_up))
    rec = json.loads(prof_up.read_text())
    expect(rec.get("release") == base_rel, f"unapplied upgrade recorded as adopted: {rec.get('release')}")
    expect(rec.get("partial", {}).get("release") == next_rel and "PR_REVIEW.md" in rec["partial"]["outstanding"],
           f"unapplied upgrade not listed as partial: {rec.get('partial')}")
    edit(canon, "## Tests to propose (new in the next release)", "## Tests to propose")
    set_release(base_rel)

    # 11. Recording doesn't renew an outdated exception; --renew does, for the
    # named file only.
    pr_cmd = up / ".github/workflows/pr-commands.yaml"
    prof = json.loads(prof_up.read_text())
    prof.pop("partial", None)
    prof["exceptions"] = [{"path": ".github/workflows/pr-commands.yaml", "reason": "adds /render"}]
    prof_up.write_text(json.dumps(prof))
    pr_cmd.write_text(pr_cmd.read_text() + "\n# /render job here\n")
    plugin.run(up, "--record", str(prof_up))
    expect(plugin.statuses(up)[".github/workflows/pr-commands.yaml"] == "exception", "new exception not pinned")
    pr_cmd.write_text(pr_cmd.read_text() + "# a second, unreviewed change\n")
    expect(plugin.statuses(up)[".github/workflows/pr-commands.yaml"] == "exception outdated", "stale exception not reported")
    plugin.run(up, "--record", str(prof_up))
    expect(plugin.statuses(up)[".github/workflows/pr-commands.yaml"] == "exception outdated",
           "ordinary --record silently renewed an outdated exception")
    expect(plugin.run(up, "--strict").returncode == 1, "a stale exception passes strict mode after --record")
    rec = json.loads(prof_up.read_text())
    expect("partial" in rec, f"a stale exception didn't keep the release partial: {rec}")
    plugin.run(up, "--record", str(prof_up), "--renew", ".github/workflows/pr-commands.yaml")
    expect(plugin.statuses(up)[".github/workflows/pr-commands.yaml"] == "exception", "--renew did not renew the exception")
    rec = json.loads(prof_up.read_text())
    expect(rec.get("release") == base_rel and "partial" not in rec, f"release not complete after renewal: {rec}")
    bad_renew = plugin.run(up, "--record", str(prof_up), "--renew", "NO_SUCH_FILE")
    expect(bad_renew.returncode != 0, "--renew accepted a path with no exception")

    # 12. --create leaves out declined ignore lines, staged or in place.
    gi_up = up / ".gitignore"
    gi_up.write_text("\n".join(l for l in gi_up.read_text().splitlines() if l not in (".env", ".Renviron")) + "\n")
    prof = json.loads(prof_up.read_text())
    prof["exceptions"].append({"path": ".gitignore", "reason": "testing", "declined_lines": [".env"]})
    prof_up.write_text(json.dumps(prof))
    expect(plugin.statuses(up)[".gitignore"] == "missing lines", "missing undeclined line not reported")
    staged = pathlib.Path(tmp) / "staged"
    plugin.run(up, "--create", str(staged))
    lines = (staged / ".gitignore").read_text().splitlines()
    expect(".Renviron" in lines and ".env" not in lines, f"staged .gitignore wrong: {lines}")
    plugin.run(up, "--create", str(up))
    lines = gi_up.read_text().splitlines()
    expect(".Renviron" in lines and ".env" not in lines, f"in-place .gitignore wrong: {lines}")
    expect(plugin.statuses(up)[".gitignore"] == "exception", "proposed .gitignore doesn't match the report")
    # Two exception entries for one file are refused, by every command alike.
    prof = json.loads(prof_up.read_text())
    prof["exceptions"].append({"path": ".gitignore", "reason": "again", "declined_lines": [".Renviron"]})
    prof_up.write_text(json.dumps(prof))
    for args in ((), ("--strict",), ("--create", str(pathlib.Path(tmp) / "dup")), ("--record", str(prof_up))):
        res = plugin.run(up, *args)
        expect(res.returncode != 0 and "one entry per file" in res.stderr,
               f"duplicate exception entries accepted by {args or 'report'}: {res.returncode} {res.stderr[:120]}")
    prof["exceptions"].pop()
    prof_up.write_text(json.dumps(prof))
    unchanged = pathlib.Path(tmp) / "unchanged"
    plugin.run(up, "--create", str(unchanged))
    expect(not (unchanged / ".gitignore").exists() and not (unchanged / ".Rbuildignore").exists(),
           "--create staged an ignore file with nothing to add")

if failures:
    sys.exit("sync_check.py tests failed:\n  " + "\n  ".join(failures))
print("sync_check.py: all tests passed.")
