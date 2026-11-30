"""Check the plugin before release.

- Every relative link in the plugin's Markdown files resolves, and every
  #anchor matches a heading in its target file.
- The manifests (plugin.json for ChatGPT, .claude-plugin/plugin.json for
  Claude) agree on name, version, description, author, license and keywords,
  and gemini-extension.json (Gemini CLI) agrees on name, version and
  description.

- No link in the plugin points outside plugin/, so an install, which copies
  only plugin/, keeps every link working. Skills link to the one copy of each
  shared file in plugin/references/ and plugin/assets/; nothing is copied.
- No skill folder holds its own references/ or assets/: shared files live
  once, at the plugin root.

- LICENSE at the root (for GitHub) and plugin/LICENSE (installed) are the same.
- Every relative link in the repository's own Markdown files (README.md,
  VALIDATION.md, SOURCES.md) resolves.
- Every link in the site's pages (site/**/*.qmd) resolves: relative links to
  another page, and links to this repository's files on GitHub
  (github.com/VagishHemmige/r-package-workflow/blob|tree/main/<path>) to a
  file or folder that exists here. Anchors on those GitHub links are checked
  against the file's headings.

The plugin is the plugin/ folder; run from anywhere: python3 check_links.py
Links inside code fences, and links in the package templates (which point
within a future package), are skipped. testing/ holds dated run records and
is not checked.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.join(ROOT, "plugin")

LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^(`{3,}).*?^\1\s*$", re.S | re.M)
HEAD = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$", re.M)


def slug(text):
    text = re.sub(r"[`*_]", "", text.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path):
    body = FENCE.sub("", open(path, encoding="utf-8").read())
    return {slug(h) for h in HEAD.findall(body)}


bad = []
for f in sorted(os.listdir(ROOT)):
    if not f.endswith(".md"):
        continue
    p = os.path.join(ROOT, f)
    for t in LINK.findall(FENCE.sub("", open(p, encoding="utf-8").read())):
        if re.match(r"^[a-z]+:", t):
            continue
        target, _, anchor = t.partition("#")
        path = os.path.normpath(os.path.join(ROOT, target)) if target else p
        if not os.path.exists(path):
            bad.append(f"{f} -> {t} (file not found)")
        elif anchor and path.endswith(".md") and anchor not in anchors(path):
            bad.append(f"{f} -> {t} (no such heading)")

SITE = os.path.join(ROOT, "site")
REPO = re.compile(r"^https://github\.com/VagishHemmige/r-package-workflow/(?:blob|tree)/main/([^)\s#]+)(?:#(\S+))?$")
REF = re.compile(r"^\[[^\]]+\]:\s*(\S+)", re.M)
for d, _, files in os.walk(SITE):
    if os.sep + "." in d:
        continue
    for f in files:
        if not f.endswith(".qmd"):
            continue
        p = os.path.join(d, f)
        rel = os.path.relpath(p, ROOT)
        body = FENCE.sub("", open(p, encoding="utf-8").read())
        for t in LINK.findall(body) + REF.findall(body):
            m = REPO.match(t)
            if m:
                path, anchor = os.path.join(ROOT, m.group(1)), m.group(2)
            elif re.match(r"^[a-z]+:", t) or t.startswith("#") or t.startswith("["):
                continue
            else:
                target, _, anchor = t.partition("#")
                path = os.path.normpath(os.path.join(d, target))
            if not os.path.exists(path):
                bad.append(f"{rel} -> {t} (not found)")
            elif anchor and path.endswith(".md") and anchor not in anchors(path):
                bad.append(f"{rel} -> {t} (no such heading)")

os.chdir(PLUGIN)
for d, _, files in os.walk("."):
    parts = os.path.normpath(d).split(os.sep)
    if any(a == "assets" and b == "package" for a, b in zip(parts, parts[1:])):
        continue
    for f in files:
        if not f.endswith(".md"):
            continue
        p = os.path.join(d, f)
        for t in LINK.findall(FENCE.sub("", open(p, encoding="utf-8").read())):
            if re.match(r"^[a-z]+:", t) or t.startswith("../../issues"):
                continue
            target, _, anchor = t.partition("#")
            path = os.path.normpath(os.path.join(d, target)) if target else p
            if path == ".." or path.startswith(".." + os.sep):
                bad.append(f"{p} -> {t} (leaves plugin/, which is all an install copies)")
            elif not os.path.exists(path):
                bad.append(f"{p} -> {t} (file not found)")
            elif anchor and path.endswith(".md") and anchor not in anchors(path):
                bad.append(f"{p} -> {t} (no such heading)")

if os.path.exists(".claude-plugin/plugin.json"):
    a = json.load(open("plugin.json", encoding="utf-8"))
    b = json.load(open(".claude-plugin/plugin.json", encoding="utf-8"))
    for k in ("name", "version", "description", "author", "license", "keywords"):
        if a.get(k) != b.get(k):
            bad.append(f"manifests differ on {k}: plugin.json and .claude-plugin/plugin.json")
    c = json.load(open(".codex-plugin/plugin.json", encoding="utf-8"))
    for k in ("name", "version", "description", "author", "keywords"):
        if a.get(k) != c.get(k):
            bad.append(f"manifests differ on {k}: plugin.json and .codex-plugin/plugin.json")
    g = json.load(open("gemini-extension.json", encoding="utf-8"))
    for k in ("name", "version", "description"):
        if a.get(k) != g.get(k):
            bad.append(f"manifests differ on {k}: plugin.json and gemini-extension.json")
if open(os.path.join(ROOT, "LICENSE"), "rb").read() != open(os.path.join(PLUGIN, "LICENSE"), "rb").read():
    bad.append("LICENSE and plugin/LICENSE differ; keep them the same")
for s in sorted(os.listdir("skills")):
    for sub in ("references", "assets"):
        if os.path.exists(os.path.join("skills", s, sub)):
            bad.append(f"skills/{s}/{sub}/ exists: shared files live once, in plugin/{sub}/")
if bad:
    sys.exit("Problems:\n  " + "\n  ".join(bad))
print("All links and anchors resolve; manifests agree; every shared file exists once.")
