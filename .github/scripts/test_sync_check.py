"""Tests for plugin/assets/scripts/sync_check.py, on throwaway packages.

Run from anywhere: python3 .github/scripts/test_sync_check.py
Standard library only; needs git. No network: the ruleset check runs against
a stand-in gh command.
"""
import json, os, pathlib, shutil, stat, subprocess, sys, tempfile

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
    plugin.run(pkg, "--create", str(pkg))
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
    plugin.run(plain, "--create", str(plain))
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

    # 5. A declared exception is reported but doesn't fail strict mode.
    prof = json.loads(prof_path.read_text())
    prof["exceptions"] = [{"path": "PR_REVIEW.md", "reason": "testing", "decision": "https://example.org/1"}]
    prof_path.write_text(json.dumps(prof))
    expect(plugin.statuses(pkg)["PR_REVIEW.md"] == "exception", "declared exception not reported")
    expect(plugin.run(pkg, "--strict").returncode == 0, "declared exception fails strict mode")
    edit(local, "## CI (changed in the package)", "## CI")

    # 6. Only the shared section of AGENTS.md is compared.
    agents = pkg / "AGENTS.md"
    edit(agents, "## Architecture\n", "## Architecture\n\n- `R/demo.R`: everything.\n")
    expect(plugin.statuses(pkg)["AGENTS.md"] == "in sync", "a package section of AGENTS.md counted as drift")
    edit(agents, "Write non-ASCII characters", "Write non-ASCII letters")
    expect(plugin.statuses(pkg)["AGENTS.md"] == "ahead", "an edit to the shared section was not reported")

    # 7. The ruleset check, against a stand-in gh.
    bin_dir = pathlib.Path(tmp) / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "gh"
    fake.write_text("#!/bin/sh\ncat <<'EOF'\n" + json.dumps([
        {"type": "pull_request", "parameters": {}},
        {"type": "required_status_checks", "parameters": {"required_status_checks": [
            {"context": "ChatGPT review"}, {"context": "Bard review"}]}}]) + "\nEOF\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    gh = json.loads(plugin.run(pkg, "--json", "--github", env=env).stdout)["github"]
    problems = " | ".join(gh.get("problems", []))
    expect("does not require 'Gemini review'" in problems, f"missing required status not reported: {gh}")
    expect("'Bard review', which the gate never sets" in problems, f"impossible required status not reported: {gh}")
    expect(plugin.run(pkg, "--strict", "--github", env=env).returncode == 1, "ruleset problems should fail strict mode")

if failures:
    sys.exit("sync_check.py tests failed:\n  " + "\n  ".join(failures))
print("sync_check.py: all tests passed.")
