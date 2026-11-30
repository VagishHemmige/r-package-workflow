"""Test plugin/assets/scripts/sync_check.py on a throwaway package.

1. A package with only a DESCRIPTION gets every shared file from --create,
   and is then in sync with all of them.
2. Editing a package-specific region is not drift.
3. Editing a shared line, removing a required ignore line, or editing the
   shared block of AGENTS.md is drift.
4. No placeholder survives rendering, and GitHub's ${{ ... }} expressions do.

Run from anywhere: python3 .github/scripts/test_sync_check.py
Standard library only; needs git.
"""
import json, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugin" / "assets" / "scripts" / "sync_check.py"
PLACEHOLDERS = ["{{Package}}", "{{pkg}}", "{{PKG}}", "{{owner}}", "{{default_branch}}", "{{date}}"]
failures = []


def run(pkg, *args):
    out = subprocess.run([sys.executable, str(SCRIPT), str(pkg), *args],
                         capture_output=True, text=True, check=True).stdout
    return out


def statuses(pkg):
    data = json.loads(run(pkg, "--json"))
    return {r["path"]: r["status"] for r in data["results"]}


def expect(cond, message):
    if not cond:
        failures.append(message)


with tempfile.TemporaryDirectory() as tmp:
    pkg = pathlib.Path(tmp) / "demoPkg"
    pkg.mkdir()
    (pkg / "DESCRIPTION").write_text(
        "Package: demoPkg\nTitle: Demo\nVersion: 0.0.0.9000\n"
        "URL: https://github.com/someone/demoPkg\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "trunk", str(pkg)], check=True)

    run(pkg, "--create", str(pkg))
    s = statuses(pkg)
    bad = {p: st for p, st in s.items() if st not in ("in sync", "present (package-owned)")}
    expect(not bad, f"fresh package not in sync: {bad}")

    for path in pkg.rglob("*"):
        if path.is_file() and ".git" not in path.parts:
            text = path.read_text(encoding="utf-8")
            left = [p for p in PLACEHOLDERS if p in text]
            expect(not left, f"{path.relative_to(pkg)} keeps placeholders {left}")
    gate = (pkg / ".github/workflows/chatgpt-review-gate.yaml").read_text(encoding="utf-8")
    expect("demopkg-automated-review" in gate, "gate marker not rendered for the package")
    expect("required for trunk" in gate, "default branch not taken from git")
    expect("${{ github.event" in gate, "GitHub expressions were altered")

    check = pkg / ".github/workflows/R-CMD-check.yaml"
    check.write_text(check.read_text(encoding="utf-8").replace(
        "real data or live services skip.", "real data skip. Edited."), encoding="utf-8")
    expect(statuses(pkg)[".github/workflows/R-CMD-check.yaml"] == "in sync",
           "an edit inside a package-specific region counted as drift")

    check.write_text(check.read_text(encoding="utf-8").replace(
        "fail-fast: false", "fail-fast: true"), encoding="utf-8")
    expect(statuses(pkg)[".github/workflows/R-CMD-check.yaml"].startswith("differs"),
           "an edit to a shared line was not reported")

    gi = pkg / ".gitignore"
    gi.write_text(gi.read_text(encoding="utf-8").replace(".Renviron\n", ""), encoding="utf-8")
    expect(statuses(pkg)[".gitignore"] == "missing lines", "a removed required line was not reported")

    agents = pkg / "AGENTS.md"
    agents.write_text(agents.read_text(encoding="utf-8").replace(
        "Silence is not approval.", "Silence is approval."), encoding="utf-8")
    expect(statuses(pkg)["AGENTS.md"].startswith("differs"), "an edit to the shared AGENTS.md block was not reported")

    agents.write_text(agents.read_text(encoding="utf-8").replace(
        "## Architecture\n", "## Architecture\n\n- `R/demo.R`: everything.\n"), encoding="utf-8")
    agents.write_text(agents.read_text(encoding="utf-8").replace(
        "Silence is approval.", "Silence is not approval."), encoding="utf-8")
    expect(statuses(pkg)["AGENTS.md"] == "in sync", "a package-specific AGENTS.md section counted as drift")

if failures:
    sys.exit("sync_check.py tests failed:\n  " + "\n  ".join(failures))
print("sync_check.py: all tests passed.")
