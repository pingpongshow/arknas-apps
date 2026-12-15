#!/usr/bin/env python3
"""Looks at the list the way an ArkNAS server does, and says what it would skip."""
import pathlib, re, struct, sys, tomllib
from urllib.parse import urlparse

KINDS = {"Media", "Files", "Home", "Downloads", "Server", "Games"}
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
ROOT = pathlib.Path(__file__).resolve().parent
wrong = []


def bad(f, why):
    wrong.append(f"{f.relative_to(ROOT)}: {why}")


def link(s):
    u = urlparse(s)
    return u.scheme in ("https", "http") and bool(u.netloc) and "@" not in u.netloc


def picture(f):
    b = f.read_bytes()
    if len(b) > 512 << 10:
        return bad(f, "it's larger than 512 kB")
    if b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return bad(f, "it isn't a PNG picture")
    w, h = struct.unpack(">II", b[16:24])
    if w > 1024 or h > 1024:
        bad(f, "it's larger than 1024 × 1024 points")


def read(f):
    if f.stat().st_size > 1 << 20:
        return bad(f, "it's larger than 1024 kB")
    try:
        return tomllib.loads(f.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        bad(f, str(e))


APP = {"title", "kind", "about", "note", "maker", "packer", "licence", "source", "docs", "help", "good", "needs", "app", "group"}
for f in sorted((ROOT / "apps").glob("*.toml")):
    if not NAME.match(f.stem):
        bad(f, "names are small letters, digits and -")
    x = read(f)
    if x is None:
        continue
    if set(x) - APP:
        bad(f, f"{sorted(set(x) - APP)} isn't known")
    if not x.get("title") or not x.get("about"):
        bad(f, "it needs a title and what it is about")
    if x.get("kind") not in KINDS:
        bad(f, "its kind is one of " + ", ".join(sorted(KINDS)))
    if ("app" in x) == ("group" in x):
        bad(f, "it has either [app] or [group]")
    if "app" in x and not x["app"].get("image"):
        bad(f, "it needs an image")
    if "group" in x and not x["group"].get("compose"):
        bad(f, "a group needs a Compose file")
    for k in ("source", "docs", "help"):
        if k in x and not link(x[k]):
            bad(f, f"{k} has to be an address with https://")
    for folder in x.get("app", {}).get("folders", []):
        if folder.get("outside") == "" and not folder.get("required"):
            bad(f, f"the folder {folder.get('inside')} is chosen by the owner, so it has to be required")
    names = {f.stem} | set(x.get("group", {}).get("icons", {}).values())
    for n in names:
        if not (ROOT / "apps/icons" / f"{n}.png").is_file():
            bad(f, f"apps/icons/{n}.png is missing")

PLUGIN = {"schema", "id", "name", "version", "author", "about", "home", "image", "command", "needs", "page", "tile", "settings", "memory_mb"}
for f in sorted((ROOT / "plugins").glob("*.toml")):
    x = read(f)
    if x is None:
        continue
    if set(x) - PLUGIN:
        bad(f, f"{sorted(set(x) - PLUGIN)} isn't known")
    if x.get("schema") != 1:
        bad(f, "schema = 1")
    if x.get("id") != f.stem:
        bad(f, "its id is the same as the file's name")
    for k in ("name", "version", "author", "about", "image"):
        if not x.get(k):
            bad(f, f"it needs {k}")
    if "home" in x and not (x["home"].startswith("https://") and link(x["home"])):
        bad(f, "home has to be an address with https://")

for f in sorted((ROOT / "apps/icons").glob("*")) + sorted((ROOT / "plugins/icons").glob("*")):
    if f.suffix != ".png" or not NAME.match(f.stem):
        bad(f, "pictures are <name>.png")
    else:
        picture(f)

print("\n".join(wrong) or "Everything can be read.")
sys.exit(1 if wrong else 0)
