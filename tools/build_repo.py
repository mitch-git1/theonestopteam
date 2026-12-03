#!/usr/bin/env python3
"""Build the Kodi repository from the sources in addons/.

    python tools/build_repo.py            validate, then build repo/ and docs/
    python tools/build_repo.py --check    validate and fail if the committed output is stale

Output (all generated - never edit by hand):
    repo/zips/addons.xml                  every addon.xml combined
    repo/zips/addons.xml.md5              checksum Kodi uses to detect changes
    repo/zips/<id>/<id>-<version>.zip     installable addon (deterministic bytes)
    repo/zips/<id>/icon.png, ...          artwork Kodi shows before installing
    docs/index.html + repository zip      Kodi file-source listing + landing page (GitHub Pages: main /docs)

Standard library only (Python 3.8+).
"""
import argparse
import hashlib
import html
import io
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADDONS_DIR = os.path.join(ROOT, "addons")
ZIPS_DIR = os.path.join(ROOT, "repo", "zips")
DOCS_DIR = os.path.join(ROOT, "docs")
REPO_ADDON_ID = "repository.theonestopteam"
GITHUB_URL = "https://github.com/mitch-git1/theonestopteam"
SITE_URL = "https://mitch-git1.github.io/theonestopteam/"
RAW_ZIPS_URL = "https://raw.githubusercontent.com/mitch-git1/theonestopteam/main/repo/zips"

ZIP_DATE = (2020, 1, 1, 0, 0, 0)  # fixed so rebuilding never changes the zip bytes
TEXT_EXTENSIONS = (".py", ".xml", ".po", ".txt", ".md", ".json")
EXCLUDED_DIRS = {"__pycache__", "screenshots"}  # screenshots are served from the repo, not shipped in the zip
EXCLUDED_FILES = {".DS_Store", "Thumbs.db"}
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(~[A-Za-z0-9.]+)?$")


class BuildError(Exception):
    pass


# ----------------------------------------------------------------- discovery
def addon_dirs():
    names = sorted(n for n in os.listdir(ADDONS_DIR) if os.path.isdir(os.path.join(ADDONS_DIR, n)))
    return [n for n in names if os.path.isfile(os.path.join(ADDONS_DIR, n, "addon.xml"))]


def read_addon(addon_id):
    path = os.path.join(ADDONS_DIR, addon_id, "addon.xml")
    with open(path, "rb") as handle:
        raw = handle.read()
    root = ET.fromstring(raw)
    return root, raw.decode("utf-8")


def asset_paths(root):
    """Relative paths of icon, fanart, banner, clearlogo and screenshots in addon.xml."""
    paths = []
    meta = next((e for e in root.findall("extension") if e.get("point") == "xbmc.addon.metadata"), None)
    assets = meta.find("assets") if meta is not None else None
    if assets is not None:
        for element in assets:
            if element.text and element.text.strip():
                paths.append(element.text.strip())
    return paths


# ---------------------------------------------------------------- validation
def validate(addon_id):
    problems = []
    base = os.path.join(ADDONS_DIR, addon_id)
    try:
        root, raw = read_addon(addon_id)
    except ET.ParseError as exc:
        return ["addon.xml is not well-formed: %s" % exc]

    if root.get("id") != addon_id:
        problems.append("addon id %r does not match its folder name" % root.get("id"))
    if not VERSION_RE.match(root.get("version", "")):
        problems.append("version %r is not in MAJOR.MINOR.PATCH form" % root.get("version"))
    for attribute in ("name", "provider-name"):
        if not root.get(attribute):
            problems.append("missing %s attribute" % attribute)
    if "\r" in raw:
        problems.append("addon.xml contains CR characters (use LF line endings)")

    meta = next((e for e in root.findall("extension") if e.get("point") == "xbmc.addon.metadata"), None)
    if meta is None:
        problems.append("missing xbmc.addon.metadata extension")
    else:
        for tag in ("summary", "description", "license", "source", "news", "platform"):
            if meta.find(tag) is None or not (meta.find(tag).text or "").strip():
                problems.append("metadata is missing <%s>" % tag)
        if addon_id != REPO_ADDON_ID and meta.find("disclaimer") is None:
            problems.append("metadata is missing <disclaimer>")

    for relative in asset_paths(root):
        if not os.path.isfile(os.path.join(base, *relative.split("/"))):
            problems.append("asset listed in addon.xml does not exist: %s" % relative)

    # Python must compile, XML must be well-formed
    for folder, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, base)
            try:
                if name.endswith(".py"):
                    with open(path, "rb") as handle:
                        compile(handle.read(), path, "exec")
                elif name.endswith(".xml"):
                    ET.parse(path)
                if name.endswith(TEXT_EXTENSIONS):
                    with open(path, "rb") as handle:
                        if b"\r\n" in handle.read():
                            problems.append("%s uses CRLF line endings" % rel)
            except (SyntaxError, ET.ParseError) as exc:
                problems.append("%s: %s" % (rel, str(exc).strip().splitlines()[-1]))

    # Image files must really be what their extension says
    for folder, _, files in os.walk(base):
        for name in files:
            path = os.path.join(folder, name)
            lower = name.lower()
            if lower.endswith((".jpg", ".jpeg", ".png")):
                with open(path, "rb") as handle:
                    head = handle.read(8)
                is_png = head.startswith(b"\x89PNG")
                is_jpg = head.startswith(b"\xff\xd8")
                if lower.endswith(".png") and not is_png or lower.endswith((".jpg", ".jpeg")) and not is_jpg:
                    problems.append("%s is not a real %s file" % (os.path.relpath(path, base), lower.rsplit(".", 1)[1].upper()))

    problems.extend(validate_strings(addon_id, base))
    return problems


def validate_strings(addon_id, base):
    """Every string id used by settings.xml and the Python code must exist in strings.po."""
    po_path = os.path.join(base, "resources", "language", "resource.language.en_gb", "strings.po")
    settings_path = os.path.join(base, "resources", "settings.xml")
    code_files = []
    for folder, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        code_files += [os.path.join(folder, f) for f in files if f.endswith(".py")]
    used = set()
    for path in code_files:
        with open(path, encoding="utf-8") as handle:
            used.update(int(n) for n in re.findall(r"\btr\((\d{5})", handle.read()))
    if os.path.isfile(settings_path):
        with open(settings_path, encoding="utf-8") as handle:
            used.update(int(n) for n in re.findall(r'(?:label|help)="(\d{5})"', handle.read()))
    if not used:
        return []
    if not os.path.isfile(po_path):
        return ["strings.po is missing but string ids are used"]
    with open(po_path, encoding="utf-8") as handle:
        defined = set(int(n) for n in re.findall(r'msgctxt "#(\d+)"', handle.read()))
    return ["string id %d is used but not defined in strings.po" % n for n in sorted(used - defined)]


# ------------------------------------------------------------------ building
def normalise_text(data, name):
    return data.replace(b"\r\n", b"\n") if name.endswith(TEXT_EXTENSIONS) else data


def build_zip_bytes(addon_id):
    base = os.path.join(ADDONS_DIR, addon_id)
    entries = []
    for folder, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        for name in sorted(files):
            if name in EXCLUDED_FILES or name.endswith((".pyc", ".pyo")):
                continue
            path = os.path.join(folder, name)
            entries.append((addon_id + "/" + os.path.relpath(path, base).replace(os.sep, "/"), path))
    entries.sort()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for arcname, path in entries:
            with open(path, "rb") as handle:
                data = normalise_text(handle.read(), arcname)
            info = zipfile.ZipInfo(arcname, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data, compresslevel=9)
    return buffer.getvalue()


def build_addons_xml(addon_ids):
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', "<addons>"]
    for addon_id in addon_ids:
        _, raw = read_addon(addon_id)
        body = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", raw).strip()
        parts.append(body)
    parts.append("</addons>")
    return ("\n".join(parts) + "\n").encode("utf-8")


def collect_outputs(addon_ids):
    """Return {absolute output path: bytes} for everything that should exist."""
    outputs = {}
    versions = {}
    for addon_id in addon_ids:
        root, _ = read_addon(addon_id)
        version = root.get("version")
        versions[addon_id] = (root.get("name"), version, root)
        zip_bytes = build_zip_bytes(addon_id)
        outputs[os.path.join(ZIPS_DIR, addon_id, "%s-%s.zip" % (addon_id, version))] = zip_bytes
        for relative in asset_paths(root):
            with open(os.path.join(ADDONS_DIR, addon_id, *relative.split("/")), "rb") as handle:
                outputs[os.path.join(ZIPS_DIR, addon_id, *relative.split("/"))] = handle.read()
        changelog = os.path.join(ADDONS_DIR, addon_id, "changelog.txt")
        if os.path.isfile(changelog):
            with open(changelog, "rb") as handle:
                outputs[os.path.join(ZIPS_DIR, addon_id, "changelog-%s.txt" % version)] = normalise_text(handle.read(), "x.txt")

    addons_xml = build_addons_xml(addon_ids)
    outputs[os.path.join(ZIPS_DIR, "addons.xml")] = addons_xml
    # No trailing newline: the file must contain exactly the 32 hex characters.
    outputs[os.path.join(ZIPS_DIR, "addons.xml.md5")] = hashlib.md5(addons_xml).hexdigest().encode("ascii")

    repo_name, repo_version, _ = versions[REPO_ADDON_ID]
    repo_zip_name = "%s-%s.zip" % (REPO_ADDON_ID, repo_version)
    outputs[os.path.join(DOCS_DIR, repo_zip_name)] = outputs[os.path.join(ZIPS_DIR, REPO_ADDON_ID, repo_zip_name)]
    outputs[os.path.join(DOCS_DIR, "index.html")] = render_index(versions, repo_zip_name).encode("utf-8")
    outputs[os.path.join(DOCS_DIR, ".nojekyll")] = b""  # tells GitHub Pages to serve the files as they are
    return outputs


def render_index(versions, repo_zip_name):
    """Landing page that doubles as the directory listing Kodi's file browser reads.

    Kodi's HTTP browser only recognises links written as <a href="..."> (href first),
    one per line. So the repository zip is listed that way, and no other link is
    allowed on this page (a stray link would show up as a bogus entry in Kodi).
    """
    cards = []
    for addon_id, (name, version, root) in sorted(versions.items(), key=lambda item: (item[0] != REPO_ADDON_ID, item[0])):
        meta = next(e for e in root.findall("extension") if e.get("point") == "xbmc.addon.metadata")
        summary = html.escape((meta.findtext("summary") or "").strip())
        cards.append(
            '<li><img src="%s/%s/icon.png" alt="" width="64" height="64">'
            "<div><strong>%s</strong> <small>v%s</small><br>%s</div></li>"
            % (RAW_ZIPS_URL, addon_id, html.escape(name), html.escape(version), summary)
        )
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Index of /theonestopteam</title>
<style>
body{font-family:system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;line-height:1.5;color:#222}
li{display:flex;gap:1rem;align-items:center;margin:.8rem 0;list-style:none} ul{padding:0}
img{border-radius:12px;background:#eee} code,pre{background:#eee;padding:.1rem .3rem;border-radius:4px}
</style>
</head>
<body>
<h1>Index of /theonestopteam</h1>
<p>The One Stop Team Kodi repository. Not affiliated with or endorsed by Team Kodi.</p>
<pre>
<a href="%(zip)s">%(zip)s</a>
</pre>
<h2>Install in Kodi</h2>
<ol>
<li>Settings, System, Add-ons: switch on <em>Unknown sources</em>.</li>
<li>Settings, File manager, Add source: enter <code>%(site)s</code> and name it <code>onestopteam</code>.</li>
<li>Add-ons, Install from zip file, onestopteam, choose <code>%(zip)s</code>.</li>
<li>Add-ons, Install from repository, then pick an addon.</li>
</ol>
<h2>Addons</h2>
<ul>
%(cards)s
</ul>
</body>
</html>
""" % {"zip": repo_zip_name, "cards": "\n".join(cards), "site": SITE_URL}


def expected_files(outputs):
    return set(outputs)


def existing_generated_files():
    found = set()
    for top in (ZIPS_DIR, DOCS_DIR):
        for folder, _, files in os.walk(top):
            for name in files:
                path = os.path.join(folder, name)
                if top == DOCS_DIR and name not in ("index.html", ".nojekyll") and not name.startswith("repository."):
                    continue  # hand-written docs (e.g. EDL_FORMAT.md) are not generated
                found.add(path)
    return found


def old_zip_is_history(path):
    """Zips of earlier versions are kept so Kodi's 'Versions' rollback works."""
    return path.startswith(ZIPS_DIR) and path.endswith(".zip")


def zips_equivalent(first, second):
    """True if two zips hold the same files with the same contents.

    Compressed bytes can differ between zlib builds (local machine vs CI), so
    comparing the raw bytes would report false differences.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(first)) as a, zipfile.ZipFile(io.BytesIO(second)) as b:
            return a.namelist() == b.namelist() and all(a.read(n) == b.read(n) for n in a.namelist())
    except zipfile.BadZipFile:
        return False


def sync(outputs, check):
    stale = []
    for path, data in sorted(outputs.items()):
        current = None
        if os.path.isfile(path):
            with open(path, "rb") as handle:
                current = handle.read()
        same = current == data or (current is not None and path.endswith(".zip") and zips_equivalent(current, data))
        if not same:
            stale.append(os.path.relpath(path, ROOT))
            if not check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as handle:
                    handle.write(data)
    for path in sorted(existing_generated_files() - expected_files(outputs)):
        if old_zip_is_history(path):
            continue
        stale.append(os.path.relpath(path, ROOT) + " (obsolete)")
        if not check:
            os.remove(path)
    if not check:  # drop directories left empty
        for top in (ZIPS_DIR, DOCS_DIR):
            for folder, _, _ in os.walk(top, topdown=False):
                if folder != top and not os.listdir(folder):
                    os.rmdir(folder)
    return stale


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="do not write; exit 1 if the output is out of date")
    args = parser.parse_args(argv)

    ids = addon_dirs()
    if REPO_ADDON_ID not in ids:
        print("error: %s not found in addons/" % REPO_ADDON_ID)
        return 2
    failed = False
    for addon_id in ids:
        problems = validate(addon_id)
        for problem in problems:
            print("  [%s] %s" % (addon_id, problem))
        failed = failed or bool(problems)
    if failed:
        print("Validation failed - nothing was built.")
        return 1

    stale = sync(collect_outputs(ids), args.check)
    if args.check:
        if stale:
            print("Generated files are out of date (run python tools/build_repo.py):")
            for item in stale:
                print("  " + item)
            return 1
        print("Repository output is up to date.")
        return 0
    print("Built %d addons; %d generated files changed." % (len(ids), len(stale)))
    for item in stale:
        print("  " + item)
    return 0


if __name__ == "__main__":
    sys.exit(main())
