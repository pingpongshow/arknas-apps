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
| `[app]` | The container: `image`, `web` (its page), `network`, `ports`, `folders`, `variables`, `devices`, `labels` |
| `[group]` | Instead of `[app]`, several containers: `compose` (a Compose file), `env` (its values), `project` (its home page), `asks` (values the owner gives), `icons` (pictures of single containers) |

In values, `{data}` becomes the program's own folder, `{zone}` the server's time zone,
`{host}` the server's address, and `{secret}` a password made up for each installation. An
empty `outside` of a folder is chosen by the owner, so it has to be `required`. If a port is taken
on a server, the owner is told who has it and which one is free, and it isn't installed before
the port is changed. In a group, give the outside port as a value such as `PORT` in `env`, so
that it can be changed without touching the Compose file.

`title`, `help`, `required` and `advanced` can stand at each port, folder, variable and device.
`advanced` ones are folded away.

In a Compose file, the label `org.arknas.webui` says where a container's page is, as `web`
does for a single one.

## A plugin

```toml
schema = 1
id = "site-watch"         # the same as the file's name
name = "Site watch"
version = "1.0.0"
author = "ArkNAS"
about = "Looks every few minutes whether your web sites answer."
home = "https://github.com/pingpongshow/arknas-apps/tree/main/plugins"
image = "docker.io/curlimages/curl:8.24.0"
tile = "Sites"            # its tile on the dashboard

[needs]
network = true            # without it, the container has no network
notices = true            # it may send messages to the owner

[[settings]]
key = "SITES"
title = "Web sites, with commas between them"
kind = "text"             # text, number, yes, secret or choice
usual = "https://example.org"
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
says how, step by step. `python3 check.py` looks at everything the way a server does; it also
runs by itself for each pull request.

Each entry is looked at before it is taken: where the image comes from, that its makers look
after it, and that it asks for no more than it needs.

## Licence

The descriptions are under the MIT licence; see `LICENSE`. The programs themselves belong to
their makers and have licences of their own.

The pictures come from [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons), under
the Apache License 2.0 (see `LICENSES/Apache-2.0.txt`), made smaller: 256 × 256, clear behind
them. `marquee.png` comes from [Marquee](https://github.com/pingpongshow/marquee) itself.
`ollama.png`, `nzbhydra2.png` and `vaultwarden.png` got a white square behind them, so that they can be seen on
dark pages. Names and logos belong to the projects they stand for, and only say which program
is meant.
