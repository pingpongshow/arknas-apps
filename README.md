# ArkNAS apps and plugins

The list of programs and plugins that an ArkNAS server offers under **Apps** and **Plugins**.
Every server fetches it from here a few minutes after it starts, and then once a day. It keeps
the last version, so the list stays there while the internet is away.

Nothing here is installed by itself. An owner reads about a program, clicks **Install**, and
looks at its ports and folders before it starts. Its image comes from its makers, such as
Docker Hub, ghcr.io or lscr.io. A plugin shows what it wants, and is only installed when the
owner agrees.

## What is in it

| Folder | What |
|---|---|
| `apps/` | One description of each program, `<name>.toml` |
| `apps/icons/` | Its picture, `<name>.png` |
| `plugins/` | One description of each plugin, `<name>.toml` |
| `plugins/icons/` | Its picture, if it has one |

Names are small letters, digits and `-`. A picture is a PNG of at most 1024 × 1024 points and
512 kB; 256 × 256 is good.

## Adding a program or a plugin

See [CONTRIBUTING.md](CONTRIBUTING.md): how to write one, try it on your own server, and
offer it here.

## Your own list

Anybody can make a list in the same form: a repository on GitHub, or any `https://` address
of a `.tar.gz` file with the folders `apps` and `plugins`. Add it under **Apps, Sources, Add a
list**. Its programs show which list they come from. Only add lists of people you trust.

A server without the internet can take a list as a file: under **Apps, Sources**, choose
**Bring a file** next to the list. GitHub gives the file of this list at
`https://codeload.github.com/pingpongshow/arknas-apps/tar.gz/HEAD`.

## A program

```toml
title = "Komga"
kind = "Media"            # Media, Files, Home, Downloads, Server or Games
about = "Shows comics and books, and keeps track of what was read."
maker = "Komga"
licence = "MIT"
source = "https://github.com/gotson/komga"
docs = "https://komga.org/docs"
good = true               # one of those to begin with
needs = ["A folder with books."]

[app]
image = "gotson/komga:latest"
web = "http://[IP]:[PORT:25600]/"
[app.pages]
project = "https://komga.org"
[[app.ports]]
outside = 25600
inside = 25600
protocol = "tcp"
title = "Web page"
[[app.folders]]
outside = "{data}"
inside = "/config"
title = "Its own settings"
advanced = true
[[app.folders]]
outside = ""
inside = "/books"
title = "Books"
required = true
[[app.variables]]
name = "TZ"
value = "{zone}"
title = "Time zone"
advanced = true
```

| Entry | Meaning |
|---|---|
| `title`, `kind`, `about` | Needed. `about` is one or two plain sentences |
| `note` | What one should know before installing it |
| `maker`, `packer` | Who makes the program, and who makes the image if that is somebody else |
| `licence`, `source`, `docs`, `help` | Its licence, and where its code, manual and help are |
| `good` | It's shown among those to begin with |
| `needs` | What it needs, in short sentences |
| `arknas` | The lowest ArkNAS version it needs, such as `"0.3.5"`; older ones list it as needing a newer ArkNAS |
| `[app]` | The container: `image`, `web` (its page), `network`, `ports`, `folders`, `variables`, `devices`, `labels`, `command`, `options`, `restart`; and `user`, `port_ranges` below |
| `[group]` | Instead of `[app]`, several containers: `compose` (a Compose file), `env` (its values), `project` (its home page), `asks` (values the owner gives), `icons` (pictures of single containers), `no_page` |
| `empty = true` | At a variable: passed even when empty, as `NAME=`. Without it an empty variable isn't passed. Only where empty means something, such as "off"; ArkNAS before 0.3.5 skips the program. In a group's `env`, `NAME="" # empty` does the same (with the quotes); other empty values that the Compose file takes from `env` aren't passed |
| `[[files]]` | Starting files: `path` below the program's own folder, `text`, and `owner` and `mode` if needed |
| `[owners]` | Owners of its own folder (`"."`) and folders below it, such as `"db" = "999:999"` |

In values, `command` and `options`, `{data}` becomes the program's own folder, `{zone}` the
server's time zone, `{host}` the server's address, and `{secret}` a password made up for each
installation (26 letters and digits). A Compose file uses `${NAME}` of its `env` instead, and
every `${NAME}` it uses needs a line in `env`. An empty `outside` of a folder is chosen by the
owner, so it has to be `required`.

| Secret | What is made |
|---|---|
| `{secret}` | 26 letters and digits |
| `{secret:hex64}` | 64 hex digits (16 to 256) |
| `{secret:len32}` | 32 letters and digits (12 to 256) |
| `{secret:digits6}` | 6 digits (4 to 32), for PINs |
| `{secret:base64:32}`, `{secret:base64url:32}` | 32 random bytes in base64 (16 to 128) |

`#name` after it, as in `{secret:hex64#key}`, gives the same value wherever it stands in one
program; its form is said once. A secret in `command` or `options` needs a name, and the same
secret has to stand alone as one of its variables (`value = "{secret#key}"`), so that it's kept
when the program is updated. A variable that is `secret` is empty (the owner types it) or made
up; a fixed password would be the same on every server.

Keys are made the same way, once, and kept with the program's secrets. The secret itself is the
private key (PEM); a part after its name is made from it:

| Mark | Is | Parts |
|---|---|---|
| `{secret:rsa2048#k}`, `{secret:rsa4096#k}` | RSA key | `.public` (PEM), `.jwks`, `.publicjwks`, `.jwk64`, `.publicjwk64`, `.jwk64pad`, `.publicjwk64pad` |
| `{secret:ec256#k}` | EC P-256 key | `.public`, `.jwks`, `.publicjwks`, `.jwk64`, `.publicjwk64`, `.jwk64pad`, `.publicjwk64pad` |
| `{secret:cert:NAME#k}` | P-256 key for a certificate of NAME (a name, an address or `{host}`), ten years | `.cert`, `.p12:PASS` |
| `{secret:vapid#k}` | VAPID private key, base64url | `.public` |
| `{secret:wireguard#k}` | WireGuard private key | `.public` |
| `{secret:nacl#k}` | NaCl (libsodium box) private key, 64 hex digits | `.public` (hex) |

As in `{secret#k.public}`. PEM keys have several lines: put them into a starting file (`mode =
"0600"`), not into a group's `env`. A part may stand among the values without its secret.
`.jwk64` is the private key as one JWK, its JSON in base64url; `.publicjwk64` the same without
the private key. The `pad` forms keep the `=` at the end, for programs that need it.
`.p12:PASS` is a PKCS #12 file (in base64) of the certificate and its key, locked with the secret
`#PASS`, which has to stand alone as one of its values, as in `PASS={secret:len24#PASS}`.

`{hash:KIND:NAME}` is the hash of the value `NAME` (a variable, an ask, or a line of `env`), made
when it's installed: `bcrypt`, `argon2id` (PHC string), `sha512crypt` or `pbkdf2` (as Werkzeug
writes it: `pbkdf2:sha256:600000$salt$hex`). The value may be made
up or typed.

`user = "1000:1000"` under `[app]` says who the program runs as; don't put `--user` into
`options`. Ports go under `ports`, not into `options`. Many ports in a row:
`port_ranges = [{ first = 50000, last = 50100, protocol = "udp", title = "Media" }]`, at most
256; each is checked as a port of its own. A program that does one job and stops has
`restart = "never"`.

Starting files are written into the program's own folder when it's installed, only if they
aren't there, and never outside that folder:

```toml
[[files]]
path = "config/settings.yml"
text = """
zone: {zone}
password: {env:ADMIN_PASSWORD}
"""
[owners]
"." = "799:799"
```

In their `text`, `{env:NAME}` is the value of the program's variable, or of its group's `env`.
`mode` is `"0644"` if nothing is said, or one of `"0600"`, `"0640"`, `"0700"`, `"0750"` and
`"0755"`, such as `"0755"` for a script and `"0600"` for a key.
Folders in `[owners]` get their owner when they're made, not later. If a port is taken
on a server, the owner is told who has it and which one is free, and it isn't installed before
the port is changed. In a group, give the outside port as a value such as `PORT` in `env`, so
that it can be changed without touching the Compose file.

`title`, `help`, `required` and `advanced` can stand at each port, folder, variable and device.
`advanced` ones are folded away.

In a Compose file, the label `org.arknas.webui` says where a container's page is, as `web`
does for a single one, such as `"http://[IP]:[PORT:${PORT}]/admin/"`. A group without a web page,
such as a database or a sync server, says `no_page = true` instead.

Setup steps run once in the container after it first starts, without a shell (name the image's
own `sh` to have one). Placeholders and `{env:NAME}` are filled in; what they print is shown
while it's installed. A step runs again on an update only if it changes.

```toml
[[setup]]
title = "Make the administrator"
command = ["app", "user", "add", "admin", "--password", "{env:ADMIN_PASSWORD}"]
service = "app"   # in a group: which service; not for a single one
user = "1000"     # optional
timeout = 300     # seconds, 120 if nothing is said, at most 1800
wait_port = 8080  # optional: a port in the container that answers first
wait_path = "/health"  # optional: a page there that answers without a 5xx
wait_time = 600   # optional: how long to wait, 300 if nothing is said
show = "Admin token"   # optional: what it prints is shown to the person under this title
```

A program that doesn't run before somebody has set it up at a command line (a sign-in, a
`--setup`) has an interactive step. Its page has a button that stops the program, runs its image
once with its folders, values and network, and this command instead of the image's, in a
console; the program starts again afterwards. It doesn't run by itself and has no timeout.

```toml
[[setup]]
title = "Sign in to Telegram"
interactive = true
entrypoint = ["python", "-m", "telegram_archive"]   # optional; else the image's own
command = ["auth"]
service = "app"                                     # in a group
```

At most 16 steps. A secret in a step needs a name that stands alone as a value. `finish = "..."`
under the program's top says what is left to do in its console (a sign-in, a wizard); it's
shown after it's installed and on its page, with a button to its console.

`show = ["ADMIN_PASSWORD"]` at the top names values that the person needs, such as a password
made up for its administrator or a token: they're shown after it's installed and on its page.

A port with `local = true` is only at 127.0.0.1 on the server, for programs whose makers say
so. In a group, write `"127.0.0.1:${PORT}:80"`.

`home = true` under `[app]` gives a single program an address of its own in the server's network
at home (a home network in Docker's settings). The owner picks the address; it's checked to be
in the network and free. Its ports are on that address, so they can be any. The server reaches
it only if that's on in Docker's settings.

An ask has a `name`, a `title`, a `kind` (`text`, `folder`, or `secret`, which is hidden as it's
typed), an optional `help`, and `optional = true` if it may stay empty. Each needs a line
`NAME=` in `env`.

## Graphics cards

`gpu.toml` says which programs can use a graphics card, and what each needs for one. ArkNAS shows
the choice when the program is installed, with the card that the server has chosen already, and
on the program's page afterwards, where it can be changed. ArkNAS before 1.1.0 doesn't read this
file; the program itself then stays as its own description says.

```toml
[[ollama]]
card = "nvidia"                   # the usual image can use it already

[[ollama]]
card = "amd"
image = "ollama/ollama:rocm"      # instead of the usual one
compute = true                    # it also needs ROCm (/dev/kfd). Only for AMD
values = { SOME_VALUE = "1" }     # variables that win over those of the program
note = "What one should know before choosing it."
```

A group names the containers that use the card, each with its own `image`, `compute` and `values`:

```toml
[[marquee]]
card = "amd"
[marquee.containers.web]
[marquee.containers.soundprint]
image = "ghcr.io/pingpongshow/marquee-soundprint:rocm"
compute = true
```

- `card` is `nvidia`, `amd` or `intel`. The first one in the file that works on a server is chosen
  for a new installation, and otherwise the processor.
- A program that doesn't work without a card is also in `needs_card`, at the top.
- Don't write devices, groups or `--gpus` here. The server knows its own, and gives a container only
  the cards of the chosen maker. What the program's own description says about them gives way.
- Take an image only if its makers publish it, under a tag that moves with their releases.

ArkNAS 1.4.4 also shows the choice for a container that wasn't installed from this list, if it has
the image of a program in `gpu.toml`. `gpu-images.toml` adds images that aren't in the list, such as
those that others make of the same program:

```toml
[[image]]
names = ["linuxserver/jellyfin", "binhex/arch-jellyfin"]   # without a version
like = "jellyfin"                 # the same choices as this program

[[image]]
names = ["ghcr.io/imagegenius/immich"]
image = "ghcr.io/imagegenius/immich:latest"   # the one without a card
[[image.gpu]]                     # written as in gpu.toml
card = "intel"
image = "ghcr.io/imagegenius/immich:openvino"
```

- `like` is for single containers whose image is the same for every card.
- `linuxserver/…` also stands for `lscr.io/linuxserver/…` and `ghcr.io/linuxserver/…`.

## A plugin

```toml
schema = 1
id = "room-climate"       # the same as the file's name
name = "Room climate"
version = "1.0.0"
author = "Sam Example"
about = "Shows the temperature of the room where the server is."
home = "https://example.org/room-climate"
image = "ghcr.io/example/room-climate:1.0.0"
tile = "Room"             # its tile on the dashboard

[needs]
network = true            # without it, the container has no network
notices = true            # it may send messages to the owner

[[settings]]
key = "TOO_HOT"
title = "Warn above this temperature"
kind = "number"           # text, number, yes, secret or choice
usual = "35"
```

A plugin runs in a container of its own, without any of the server's rights, and gets only
what it asks for under `needs`: `api` (such as `storage:read`), `network`, `notices`, `keep`
(a folder of its own at `/data`), `folders`, `devices`, or `host` with the reason why it needs
full control of the server. Owners are warned clearly about each. Ask for as little as you can.
If a new version wants more, the owner has to agree again.

The container finds a socket at the path in `ARKNAS_API`:

| Request | What it does |
|---|---|
| `GET /api/v1/plugin` | Its name on this server, and the version of ArkNAS |
| `PUT /api/v1/plugin/tile` | Sets its tile: `{"lines": [{"name": "Now", "value": "24 °C", "kind": "good"}]}` |
| `POST /api/v1/plugin/notice` | Sends a message: `{"key": "hot", "level": "warning", "title": "It's hot"}` |
| `GET /api/v1/openapi.json` | Describes everything else. A plugin can use what its `needs.api` allows |

## Adding or changing an entry

Open a pull request with the description and its picture; [CONTRIBUTING.md](CONTRIBUTING.md)
says how, step by step. `python3 check.py` looks at everything the way a server does, and with
the same rules as ArkNAS's own tests; it also runs by itself for each pull request.

Each entry is looked at before it is taken: where the image comes from, that its makers look
after it, and that it asks for no more than it needs.

## Licence

The descriptions are under the MIT licence; see `LICENSE`. The programs themselves belong to
their makers and have licences of their own.

The pictures come from [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons), under
the Apache License 2.0 (see `LICENSES/Apache-2.0.txt`), made smaller: 256 × 256, clear behind
them. `marquee.png` comes from [Marquee](https://github.com/pingpongshow/marquee) itself.
`a-vault.png` comes from [A-Vault](https://github.com/pingpongshow/A-Vault) itself.
`stitchmap.png` comes from [StitchMap](https://github.com/pingpongshow/StitchMap-Web) itself.
`twenty.png`, `appsmith.png`, `potato-mesh.png`, `remoteterm-meshcore.png`, `corescope.png` and
`meshcore-bot.png` come from the repositories of those programs.
`ollama.png`, `nzbhydra2.png`, `vaultwarden.png`, `ghost.png`, `jackett.png`,
`kong.png`, `victoriametrics.png`, `medusa.png`,
`github-runner.png`, `synapse.png`, `wallabag.png`, `miniflux.png`, `xwiki.png`,
`teslamate.png`, `kanboard.png`,
`healthchecks.png`, `twingate.png`, `memos.png`,
`postfix-relay.png`, `libretranslate.png`, `localai.png`, `frigate.png`, `headscale.png`,
`crafty.png`, `backrest.png`,
`dont-starve-together.png`, `synapse-admin.png`, `tubearchivist.png`,
`pigallery2.png`, `2fauth.png`, `zoraxy.png`,
`lldap.png`, `tasmobackup.png`, `ripe-atlas.png`,
`cups-airprint.png`, `part-db.png`,
`libreoffice.png`, `borg-ui.png`,
`grav.png`, `enclosed.png`,
`beaverhabits.png`,
`github-desktop.png`,
`owncast.png`,
`borgitory.png`,
`lancommander.png`,
`binner.png`,
`tubesync.png`,
`wifi-card.png`,
`scratch-map.png`, `calligra.png`,
`nightscout-librelink-up.png`, `versitygw.png`, `textpod.png`, `corvus.png`, `lore-server.png`, `llama-cpp.png`, `llama-cpp-cuda.png`, `wondermoney.png`, `whisperlivekit.png`, `hermes-agent.png`, `ngrok.png`, `cups.png`, `ryot.png`, `koillection.png`, `onedev.png`, `slash.png`, `adbtuner.png`, `domain-watchdog.png`, `ferretdb.png`, `mail-archiver.png`, `gameyfin.png`, `whisper-secrets.png`, `ergo.png`, `borgmatic.png`, `radiance.png`, `thunderhub.png`, `prusa-connect.png`, `pirarara-ai.png`, `karakeep.png`, `tika.png`, `cops.png`, `chirpstack-gateway-bridge.png`, `magicmirror.png`, `miniserve.png`, `retroarch.png`, `kikiri-tts-german-wyoming.png`, `affine.png`, `penpot.png`, `plane.png`, `woodpecker.png` and `openwebrx-plus.png` got a white square behind them, so that they
can be seen on dark pages. Names and logos belong to the projects they stand for, and only say which program
is meant.
Pictures that show only a letter or two on a coloured square were made for this list.
