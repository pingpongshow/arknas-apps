#!/usr/bin/env python3
"""Looks at the list the way an ArkNAS server does, and says what it would skip or what its tests
would find. The rules have the same names as in ArkNAS (internal/appstore/lint.go), whose tests
run this file and compare.

  python3 check.py            what is wrong, in words
  python3 check.py --json     the same, as JSON: [{"id", "rule", "text"}]
  python3 check.py --reserved the ports that the server keeps
"""
import json, pathlib, posixpath, re, struct, sys, tomllib
from urllib.parse import urlparse

KINDS = {"Media", "Files", "Home", "Downloads", "Server", "Games"}
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
ROOT = pathlib.Path(__file__).resolve().parent
wrong = []

# The ports that the server keeps for itself, by protocol: (first, last, what).
RESERVED = [
    ("tcp", 22, 22, "Command line (SSH)"),
    ("tcp", 80, 80, "The server's pages"), ("tcp", 443, 443, "The server's pages"),
    ("tcp", 111, 111, "Shares for Linux (NFS)"), ("tcp", 2049, 2049, "Shares for Linux (NFS)"), ("tcp", 20048, 20050, "Shares for Linux (NFS)"),
    ("udp", 111, 111, "Shares for Linux (NFS)"), ("udp", 20048, 20050, "Shares for Linux (NFS)"),
    ("udp", 137, 138, "Shares for Windows and Mac (SMB)"), ("tcp", 139, 139, "Shares for Windows and Mac (SMB)"), ("tcp", 445, 445, "Shares for Windows and Mac (SMB)"),
    ("tcp", 514, 514, "Logs of other devices"), ("udp", 514, 514, "Logs of other devices"),
    ("tcp", 3493, 3493, "Battery backup for other computers"),
    ("udp", 3702, 3702, "Being found in the network"), ("udp", 5353, 5353, "Being found in the network"), ("udp", 5355, 5355, "Being found in the network"),
    ("tcp", 5355, 5355, "Being found in the network"), ("tcp", 5357, 5357, "Being found in the network"),
    ("tcp", 5900, 5999, "Screens of virtual machines (VNC)"),
    ("tcp", 8800, 8800, "The home page"),
    ("udp", 41641, 41641, "Tailscale"),
    ("udp", 51820, 51820, "VPN"),
]
KEPT = {f"{proto} {p}": what for proto, a, b, what in RESERVED for p in range(a, b + 1)}

ASK_KINDS = ["folder", "text", "secret"]
SECRET = re.compile(r"\{secret(?::([a-z0-9]+(?::[A-Za-z0-9.-]+)?))?(?:#([A-Za-z0-9_-]+)(?:\.([a-z0-9]+)(?::([A-Za-z0-9_-]+))?)?)?\}")
PLACEHOLDER = re.compile(r"\{[a-z][a-z0-9]*(?:[:#][A-Za-z0-9:#._-]*)?\}")
HASH = re.compile(r"\{hash:([a-z0-9]+):([A-Za-z_][A-Za-z0-9_]*)\}")
HASH_KINDS = ["bcrypt", "argon2id", "sha512crypt", "pbkdf2"]
# Keys and the parts that are made from them; the secret itself is the private part.
KEY_PARTS = {"rsa2048": ["public", "jwks", "publicjwks", "jwk64", "publicjwk64", "jwk64pad", "publicjwk64pad"], "rsa4096": ["public", "jwks", "publicjwks", "jwk64", "publicjwk64", "jwk64pad", "publicjwk64pad"], "ec256": ["public", "jwks", "publicjwks", "jwk64", "publicjwk64", "jwk64pad", "publicjwk64pad"],
             "cert": ["cert", "p12"], "vapid": ["public"], "wireguard": ["public"], "nacl": ["public"]}
CERT_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
SERVICE_LINE = re.compile(r"^  ([A-Za-z0-9._-]+):")
MOST_STEPS, MOST_STEP, MOST_ARGS, MOST_ARG = 16, 1800, 64, 16 << 10
FORM = re.compile(r"^(?:(hex|len|digits)([0-9]+)|(base64|base64url):([0-9]+))$")
LIMITS = {"hex": (16, 256), "len": (12, 256), "digits": (4, 32), "base64": (16, 128), "base64url": (16, 128)}
ENV_MARK = re.compile(r"\{env:([A-Za-z_][A-Za-z0-9_]*)\}")
WEB_LABEL = re.compile(r'org\.arknas\.webui: "https?://\[IP\]:\[PORT:([0-9]+|\$\{[A-Za-z0-9_]+\})\][^"]*"')
ANY_LABEL = re.compile(r"org\.arknas\.webui:")
COMPOSE_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
ENV_LINE = re.compile(r"(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)=")
PUBLISH = re.compile(r"(^|\s)(-p|--publish)(\s|=|$)|(^|\s)-p[0-9]")
USER_OPTION = re.compile(r"(^|\s)(-u|--user)(\s|=|$)")
OWNER = re.compile(r"^[0-9]{1,9}(:[0-9]{1,9})?$")
USER = re.compile(r"^[a-z0-9_][a-z0-9_.-]{0,31}(:[a-z0-9_][a-z0-9_.-]{0,31})?$")
MOST_IN_RANGE, MOST_FILE = 256, 64 << 10
MODES = ["0600", "0640", "0644", "0700", "0750", "0755"]  # nobody else may write, no other rights


def bad(f, why, rule="read", id=None):
    wrong.append({"id": id or f.stem, "rule": rule, "text": why, "file": str(f.relative_to(ROOT))})


def link(s):
    u = urlparse(s)
    return u.scheme in ("https", "http") and bool(u.netloc) and "@" not in u.netloc


PROCESS = re.compile(r"^/proc/(self|thread-self|\d+)(/|$)")


def within(p, d):
    return p == d or p.startswith(d + "/")


def banned(p):
    """Says why the server won't give a folder of its own to a container, as ArkNAS does."""
    p = posixpath.normpath(p)
    for old, new in (("/var/run", "/run"), ("/var/lock", "/run/lock")):
        if within(p, old):
            p = new + p[len(old):]
    if p in ("/", "/mnt", "/etc", "/run", "/var") or within(p, "/etc/arknas") or within(p, "/run/arknas") or PROCESS.match(p):
        return f"{p} isn't given to containers, because the server's own settings and drives are there"
    if within(p, "/mnt") and "/.arknas-" in p:
        return f"{p} isn't given to containers, because the server keeps its own files there"


def picture(f):
    b = f.read_bytes()
    if len(b) > 512 << 10:
        return bad(f, "it's larger than 512 kB", "picture")
    if b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return bad(f, "it isn't a PNG picture", "picture")
    w, h = struct.unpack(">II", b[16:24])
    if w > 1024 or h > 1024:
        bad(f, "it's larger than 1024 × 1024 points", "picture")


def read(f):
    if f.stat().st_size > 1 << 20:
        return bad(f, "it's larger than 1024 kB")
    try:
        return tomllib.loads(f.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        bad(f, str(e))


def kind(form):
    k = (form or "").partition(":")[0]
    return k if k in KEY_PARTS else ""


def many_lines(form, part):
    k = kind(form)
    return k in ("rsa2048", "rsa4096", "ec256") and part in ("", None, "public") or k == "cert" and part != "p12"


def unknown(s):
    """Whether a text has a placeholder that isn't filled; hashes are made when it's installed."""
    return PLACEHOLDER.search(HASH.sub("", s))


def services(compose):
    out, inside = [], False
    for line in compose.splitlines():
        if line.startswith("services:"):
            inside = True
        elif line and line[0] not in " #":
            inside = False
        elif inside and SERVICE_LINE.match(line):
            out.append(SERVICE_LINE.match(line)[1])
    return out


def secret_form(form):
    """Says what is wrong with the form of a secret, as in {secret:hex64}."""
    if not form:
        return None
    if kind(form):
        k, _, arg = form.partition(":")
        if arg and k != "cert" or k == "cert" and not CERT_NAME.match(arg):
            return f"{{secret:{form}}} isn't a form that can be made"
        return None
    m = FORM.match(form)
    if not m:
        return f"{{secret:{form}}} isn't a form that can be made"
    k, size = (m[1] or m[3]), int(m[2] or m[4])
    lo, hi = LIMITS[k]
    if not lo <= size <= hi:
        return f"{{secret:{form}}} has to be of {lo} to {hi}"


def fill(s):
    """What a value is on a server: the known placeholders filled in."""
    for k in ("{data}", "{zone}", "{host}"):
        s = s.replace(k, "x")
    return SECRET.sub("s", s)


def below(p):
    return p != "" and not p.startswith("/") and posixpath.normpath(p) == p and p not in (".", "..") and not p.startswith("../")


def ranges(rs):
    out = []
    for r in rs:
        a, b, proto = r.get("first", 0), r.get("last", 0), r.get("protocol", "")
        if a < 1 or b > 65535 or b < a or b - a >= MOST_IN_RANGE or proto not in ("tcp", "udp"):
            return None, f"the ports {a}-{b}/{proto} aren't a row of at most {MOST_IN_RANGE} tcp or udp ports"
        out += [{"outside": p, "inside": p, "protocol": proto} for p in range(a, b + 1)]
    return out, None


def env_names(env):
    return ENV_LINE.findall(env)


def readable(f, x):
    """What the server says when it reads it; it skips the program then."""
    n = len(wrong)
    if not NAME.match(f.stem):
        bad(f, "names are small letters, digits and -")
    if set(x) - APP:
        bad(f, f"{sorted(set(x) - APP)} isn't known")
    if "arknas" in x and not (isinstance(x["arknas"], str) and re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,4}){0,3}", x["arknas"])):
        bad(f, "arknas is a version such as 0.3.5")
    if not x.get("title") or not x.get("about"):
        bad(f, "it needs a title and what it is about")
    if x.get("kind") not in KINDS:
        bad(f, "its kind is one of " + ", ".join(sorted(KINDS)))
    if ("app" in x) == ("group" in x):
        bad(f, "it has either [app] or [group]")
    app, group = x.get("app", {}), x.get("group", {})
    if "app" in x and not app.get("image"):
        bad(f, "it needs an image")
    if "group" in x and not group.get("compose"):
        bad(f, "a group needs a Compose file")
    if set(group) - GROUP:
        bad(f, f"{sorted(set(group) - GROUP)} isn't known in [group]")
    for v in app.get("variables", []) if isinstance(app, dict) else []:
        if "empty" in v and not isinstance(v["empty"], bool):
            bad(f, f"empty of the value {v.get('name')} is true or false")
        elif v.get("empty") and v.get("required"):
            bad(f, f"the value {v.get('name')} can't be required and passed when empty")
    seen = set()
    for g in x.get("files", []):
        p, t, o = g.get("path", ""), g.get("text", ""), g.get("owner", "")
        if not below(p):
            bad(f, f"the file {p!r} has to be a path below the program's own folder")
        elif p in seen:
            bad(f, f"the file {p} is there twice")
        elif len(t.encode()) > MOST_FILE:
            bad(f, f"the file {p} is larger than {MOST_FILE >> 10} kB")
        elif o and not OWNER.match(o):
            bad(f, f"the owner of {p} is a number such as 1000:1000")
        elif "mode" in g and g["mode"] not in MODES:
            bad(f, f"the mode of {p} is one of {', '.join(MODES)}")
        seen.add(p)
    for p, who in x.get("owners", {}).items():
        if not below(p) and p != ".":
            bad(f, f"the folder {p!r} has to be the program's own one (\".\") or below it")
        elif not isinstance(who, str) or not OWNER.match(who):
            bad(f, f"the owner of {p} is a number such as 1000:1000")
    if app.get("user") and not USER.match(app["user"]):
        bad(f, f"the user {app['user']!r} is a name or number, with a group after : if it needs one")
    if ranges(app.get("port_ranges", []))[1]:
        bad(f, ranges(app.get("port_ranges", []))[1])
    if app.get("home") and app.get("network", "bridge") != "bridge":
        bad(f, "a program with an address of its own at home has no other network")
    steps = x.get("setup", [])
    if len(steps) > MOST_STEPS:
        bad(f, f"it has more than {MOST_STEPS} setup steps")
    for i, st in enumerate(steps[:MOST_STEPS], 1):
        at, cmd, t = f"setup step {i}", st.get("command", []), st.get("timeout", 0)
        if not st.get("title"):
            bad(f, f"{at} needs a title")
        elif not cmd or len(cmd) > MOST_ARGS or not cmd[0]:
            bad(f, f"{at} needs a command of at most {MOST_ARGS} words")
        elif "group" in x and not st.get("service"):
            bad(f, f"{at} needs the service of the group that it runs in")
        elif "app" in x and st.get("service"):
            bad(f, f"{at} is of a single container, so it has no service")
        elif st.get("user") and not USER.match(st["user"]):
            bad(f, f"{at}: the user {st['user']!r} is a name or number")
        elif st.get("interactive") and (st.get("show") or st.get("wait_port")):
            bad(f, f"{at} is done by somebody, so it shows nothing and waits for nobody")
        elif not 0 <= st.get("wait_port", 0) <= 65535:
            bad(f, f"{at} waits for a port that can't be")
        elif (st.get("wait_path") or st.get("wait_time")) and not st.get("wait_port"):
            bad(f, f"{at} waits for a page or a time, so it needs wait_port")
        elif st.get("wait_path") and not st["wait_path"].startswith("/"):
            bad(f, f"{at}: wait_path begins with /")
        elif not 0 <= st.get("wait_time", 0) <= MOST_STEP:
            bad(f, f"{at} may wait at most {MOST_STEP} seconds")
        elif len(st.get("show", "")) > 80:
            bad(f, f"{at}: what it shows has a title of at most 80 characters")
        elif st.get("interactive") and t:
            bad(f, f"{at} is done by somebody, so it has no timeout")
        elif not st.get("interactive") and st.get("entrypoint"):
            bad(f, f"{at} runs in the program's own container, so it has no entrypoint")
        elif len(st.get("entrypoint", [])) > MOST_ARGS:
            bad(f, f"{at} has an entrypoint of more than {MOST_ARGS} words")
        elif not 0 <= t <= MOST_STEP:
            bad(f, f"{at} may take at most {MOST_STEP} seconds")
        elif any(len(w) > MOST_ARG for w in cmd + st.get("entrypoint", [])):
            bad(f, f"{at} has a word longer than {MOST_ARG >> 10} kB")
    for n in x.get("show", []):
        if n not in [v.get("name") for v in app.get("variables", [])] and n not in env_names(group.get("env", "")):
            bad(f, f"it shows {n}, which isn't one of its values")
    if app.get("home") and any(p.get("local") for p in app.get("ports", [])):
        bad(f, "a program with an address of its own at home has no ports at 127.0.0.1")
    for q in group.get("asks", []):
        if q.get("kind") not in ASK_KINDS:
            bad(f, f"the value {q.get('name')} is one of the kinds {', '.join(ASK_KINDS)}")
    texts = [group.get("env", ""), app.get("command", ""), app.get("options", "")]
    texts += [v.get("value", "") for v in app.get("variables", [])] + [d.get("outside", "") for d in app.get("folders", [])]
    texts += [g.get("text", "") for g in x.get("files", [])]
    texts += [w for st in steps for w in st.get("command", []) + st.get("entrypoint", [])]
    forms, parts, names = {}, [], set()
    for t in texts:
        t = t.replace("{host}", "host")  # a certificate may be for the server's address
        for m in SECRET.finditer(t):
            if secret_form(m[1]):
                bad(f, secret_form(m[1]))
            if m[3]:
                parts.append(m)
            names.add(m[2])
            if m[2] and m[1] and forms.get(m[2]) and forms[m[2]] != m[1]:
                bad(f, f"the secret #{m[2]} has two forms")
            if m[2] and m[1]:
                forms[m[2]] = m[1]
    for m in parts:
        form = m[1] or forms.get(m[2], "")
        if m[3] not in KEY_PARTS.get(kind(form), []):
            bad(f, f"{m[0]}: the secret #{m[2]} of the form {form!r} has no part .{m[3]}")
        elif m[3] == "p12" and not m[4]:
            bad(f, f"{m[0]} needs a password: .p12:NAME, where NAME is another secret")
        elif m[3] != "p12" and m[4]:
            bad(f, f"{m[0]}: only .p12 has a password")
        elif m[4] and (m[4] not in names or m[4] == m[2] or kind(forms.get(m[4], ""))):
            bad(f, f"{m[0]}: its password #{m[4]} has to be another secret of the program, not a key")
    x["_forms"] = forms
    return len(wrong) == n


def lint(f, x):
    """What ArkNAS's tests say of a program that can be read."""
    say = lambda rule, why: bad(f, why, rule)
    app, group = x.get("app", {}), x.get("group", {})
    # Where each secret with a name stands. One that stands in several places, in the command or
    # options, or within a value, has to be a value of its own, so that it can be kept.
    lone, used = set(), {}

    def mark(t, place):
        for m in SECRET.finditer(t):
            if m[4]:  # a password, which the program needs as one of its values
                used.setdefault(m[4], set()).add("password")
            if not m[2]:
                continue
            if place == "value" and not m[3] and m[0] == t.strip():
                lone.add(m[2])
            elif not (place == "value" and m[3]):  # a part among the values is kept with them
                used.setdefault(m[2], set()).add(place)

    for k in ("source", "docs", "help"):
        if k in x and not link(x[k]):
            say("item", f"{k} has to be an address with https://")
    page = group.get("project", "") if "group" in x else app.get("pages", {}).get("project", "")
    if not (page.startswith("https://") and link(page)) or not (x.get("source", "").startswith("https://") and link(x["source"])):
        say("item", "it needs addresses with https:// of its page and its code")
    for g in x.get("files", []):
        mark(g.get("text", ""), "file")
        for n in ENV_MARK.findall(g.get("text", "")):
            if n not in [v.get("name") for v in app.get("variables", [])] and n not in env_names(group.get("env", "")):
                say("files", f"the file {g.get('path')} uses {{env:{n}}}, which isn't one of its values")
    var_names = [v.get("name") for v in app.get("variables", [])]
    for i, st in enumerate(x.get("setup", []), 1):
        for w in st.get("command", []) + st.get("entrypoint", []):
            mark(w, "setup")
            for m in SECRET.finditer(w):
                if not m[2]:
                    say("setup", f"setup step {i} makes a secret that nobody would know; give it a #name that stands alone as one of its values")
            for n in ENV_MARK.findall(w):
                if n not in var_names and n not in env_names(group.get("env", "")):
                    say("setup", f"setup step {i} uses {{env:{n}}}, which isn't one of its values")
            plain = w
            for k in ("{data}", "{zone}", "{host}"):
                plain = plain.replace(k, "")
            if unknown(ENV_MARK.sub("", SECRET.sub("", plain))):
                say("setup", f"setup step {i} has a placeholder that isn't known")
        if "group" in x and st.get("service") not in services(group.get("compose", "")):
            say("setup", f"setup step {i} runs in {st.get('service')}, which isn't a service of the Compose file")

    def hashes(t, names):
        for m in HASH.finditer(t):
            if m[1] not in HASH_KINDS or m[2] not in names:
                say("hash", f"{m[0]} needs a hash of {', '.join(HASH_KINDS)} and one of its values")

    if "group" in x:
        env, compose = group.get("env", ""), group["compose"]
        names = env_names(env)
        for line in env.splitlines():
            # NAME="" # empty keeps an empty value for a program that reads it as "off"; without
            # the quotes, Compose would pass the comment itself.
            if re.match(r"\s*(export\s+)?[A-Za-z_][A-Za-z0-9_]*=\s*#", line):
                say("empty", f"{line.strip()}: Compose passes the comment as the value; write NAME=\"\" # empty")
        for line in env.split("\n"):
            for m in SECRET.finditer(line):
                if many_lines(m[1] or x["_forms"].get(m[2], ""), m[3]):
                    say("keys", f"{m[0]} makes several lines, which can't stand in env; put it into a file")
        hashes(env, names)
        for q in group.get("asks", []):
            if q.get("kind") not in ASK_KINDS or not q.get("title") or q.get("name") not in names:
                say("ask", f"the value {q.get('name')} needs a title, a kind of {', '.join(ASK_KINDS)}, and a line {q.get('name')}= in env")
        for line in env.splitlines(keepends=True):
            mark(line.partition("=")[2], "value")
        if unknown(fill(env)):
            say("placeholder", "its env has a placeholder that isn't known")
        if PLACEHOLDER.search(compose):
            say("compose", "the Compose file has a placeholder; put it into env and use ${NAME}")
        missing = []
        for n in COMPOSE_VAR.findall(compose.replace("$$", "")):
            if n not in names and n not in missing:
                missing.append(n)
                say("compose-var", f"the Compose file uses ${{{n}}}, which isn't in env")
        if group.get("no_page") and ANY_LABEL.search(compose):
            say("page", "it says no_page, but has an org.arknas.webui label")
        elif not group.get("no_page") and not WEB_LABEL.search(compose):
            say("page", 'it has no link to its page: a label org.arknas.webui: "http://[IP]:[PORT:${PORT}]/", or no_page = true')
    else:
        for d in app.get("folders", []):
            inside, outside = d.get("inside", ""), d.get("outside", "")
            if unknown(fill(outside)) or outside == "" and not d.get("required"):
                say("folder", f"the folder {inside} is chosen by the owner, so it has to be required, or has an unknown placeholder")
            if not inside.startswith("/") or posixpath.normpath(inside) == "/":
                say("valid", f"{inside!r} can't be a folder in the container")
            if outside.startswith("/") and banned(outside):
                say("valid", banned(outside))
        for d in app.get("devices", []):
            if not posixpath.normpath(d.get("outside", "")).startswith("/dev/"):
                say("valid", f"{d.get('outside')!r} isn't a device")
        for v in app.get("variables", []):
            t = v.get("value", "")
            mark(t, "value")
            if unknown(fill(t)):
                say("placeholder", f"the value {v.get('name')} has a placeholder that isn't known")
            if v.get("secret") and t != "" and not SECRET.search(t) and not HASH.search(t):
                say("secret", f"the secret {v.get('name')} has a fixed value, the same on every server; leave it empty or use {{secret}}")
        for v in app.get("variables", []):
            hashes(v.get("value", ""), var_names)
        command, options = app.get("command", ""), app.get("options", "")
        hashes(command + " " + options, var_names)
        mark(command, "command")
        mark(options, "command")
        for m in SECRET.finditer(command + " " + options):
            if not m[2]:
                say("secret-shared", "a secret in the command or options needs a #name, and has to stand alone as one of its values")
        if unknown(fill(command)) or unknown(fill(options)):
            say("placeholder", "its command or options have a placeholder that isn't known")
        if PUBLISH.search(options):
            say("options", "ports are given as ports, not in options, so that they're checked")
        if USER_OPTION.search(options):
            say("options", "the user is given as user, not in options")
        ports = [] if app.get("home") else app.get("ports", []) + (ranges(app.get("port_ranges", []))[0] or [])
        for p in ports:
            by = KEPT.get(f"{p.get('protocol', '')} {p.get('outside')}")
            if by:
                say("reserved", f"it wants {p.get('protocol', '')} {p.get('outside')}, which the server keeps for {by}")
    for n in sorted(n for n, p in used.items() if n not in lone and (len(p) > 1 or p & {"command", "value", "password"})):
        say("secret-shared", f"the secret #{n} has to stand alone as one of its values, so that it can be kept")


APP = {"arknas", "title", "kind", "about", "note", "finish", "setup", "show", "maker", "packer", "licence", "source", "docs", "help", "good", "needs", "app", "group", "files", "owners"}
GROUP = {"project", "env", "compose", "asks", "icons", "no_page"}
for f in sorted((ROOT / "apps").glob("*.toml")):
    x = read(f)
    if x is None:
        continue
    if readable(f, x):
        lint(f, x)
    names = {f.stem} | set(x.get("group", {}).get("icons", {}).values())
    for n in names:
        if not (ROOT / "apps/icons" / f"{n}.png").is_file():
            bad(f, f"apps/icons/{n}.png is missing", "picture")

# gpu.toml: which programs can use a graphics card, and what each needs for one.
GPU_CARDS = ["nvidia", "amd", "intel"]
IMAGE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._:/@-]{0,254}$")
f = ROOT / "gpu.toml"
gpus = read(f) if f.is_file() else None
for name, options in (gpus or {}).items():
    def no(why):
        bad(f, f"{name}: {why}" if name != "needs_card" else why, "gpu", name)
    if name == "needs_card":
        for n in options:
            if n not in gpus:
                bad(f, f"{n} needs a card, but there is no [[{n}]]", "gpu", n)
        continue
    at = ROOT / "apps" / f"{name}.toml"
    if not at.is_file():
        no("there is no such program")
        continue
    x, seen = read(at) or {}, set()
    many = bool(x.get("group", {}).get("compose"))
    if not isinstance(options, list):
        no(f"it's written as [[{name}]]")
        continue
    for o in options:
        card, parts = o.get("card"), o.get("containers", {})
        if card not in GPU_CARDS or card in seen:
            no(f"card is one of {', '.join(GPU_CARDS)}, each only once")
        seen.add(card)
        if set(o) - {"card", "note", "image", "compute", "values", "containers"} or any(set(p) - {"image", "compute", "values"} for p in parts.values()):
            no("it has keys that aren't known")
        if many and (not parts or {"image", "compute", "values"} & set(o)):
            no("it's a group, so each choice names its containers")
        if not many and parts:
            no("it's a single container, so it has no containers to name")
        for n in parts if many else []:
            if n not in services(x["group"]["compose"]):
                no(f"{n} isn't a container of its Compose file")
        for p in [o, *parts.values()]:
            if "image" in p and not IMAGE.match(p["image"]):
                no(f"{p['image']} isn't the name of an image")
            if p.get("compute") and card != "amd":
                no("compute is only for cards of AMD")
            if any(not isinstance(v, str) for v in p.get("values", {}).values()):
                no("values are texts, in quotes")

# gpu-images.toml: other images of such programs.
f = ROOT / "gpu-images.toml"
others, seen = (read(f) or {}) if f.is_file() else {}, set()
if set(others) - {"image"}:
    bad(f, f"{sorted(set(others) - {'image'})} isn't known", "gpu")
for x in others.get("image", []):
    names, own, like = x.get("names", []), x.get("gpu", []), x.get("like")
    def no(why):
        bad(f, f"{', '.join(names)}: {why}", "gpu", (names or ["gpu-images"])[0])
    if set(x) - {"names", "like", "image", "gpu"}:
        no("it has keys that aren't known")
    if not names or any(not IMAGE.match(n) or ":" in n.rsplit("/", 1)[-1] or "@" in n for n in names):
        no("names are images without a version")
    if seen & set(names) or len(set(names)) < len(names):
        no("an image is in the file twice")
    seen |= set(names)
    if like and (own or "image" in x) or not like and not own:
        no("it's like a program of gpu.toml, or has choices of its own")
    if like and (like not in (gpus or {}) or any("image" in o or "containers" in o for o in gpus[like])):
        no(f"{like} isn't in gpu.toml, or needs images of its own")
    if any("image" in o for o in own) and not x.get("image"):
        no("it needs image, the one without a card")
    cards = [o.get("card") for o in own]
    if len(set(cards)) < len(cards) or set(cards) - set(GPU_CARDS):
        no(f"card is one of {', '.join(GPU_CARDS)}, each only once")
    for o in [x, *own]:
        if "image" in o and not IMAGE.match(o["image"]):
            no(f"{o['image']} isn't the name of an image")
    if any(set(o) - {"card", "note", "image", "compute", "values"} or o.get("compute") and o.get("card") != "amd" for o in own):
        no("a choice has keys that aren't known, or compute for a card that isn't AMD's")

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
        bad(f, "pictures are <name>.png", "picture")
    else:
        picture(f)

if "--reserved" in sys.argv:
    print("\n".join(f"{k}\t{KEPT[k]}" for k in sorted(KEPT)))
    sys.exit(0)
if "--json" in sys.argv:
    print(json.dumps([{k: w[k] for k in ("id", "rule", "text")} for w in wrong], indent=1))
else:
    print("\n".join(f"{w['file']}: {w['text']} ({w['rule']})" for w in wrong) or "Everything can be read.")
sys.exit(1 if wrong else 0)
