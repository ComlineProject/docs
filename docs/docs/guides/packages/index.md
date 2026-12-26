# Packages & dependencies

A Comline **package** (historically *congregation*) is a directory with a
manifest and one or more schema files:

```text title="package directory structure"
my-api/
├── config.idp         # the manifest
├── comline.toml       # consumer-side: where generated code goes (see below)
├── src/
│   └── *.ids          # the schemas
└── .comline/          # content-addressable store (appears after the first build)
```

## Manifest

```idp title="config.idp"
congregation my_api
id = "3f2a9c41d07e4b1c8a65f2e0d91b7c34"
specification_version = 1

code_generation = {
    languages = {
        rust#1.85.0 = {}
        typescript#5.0 = {}
    }
}
```

Every key, its syntax and what it does is in the
[`config.idp` reference](../../reference/package/manifest.md). The ones
with more to them have their own sections below: [wire defaults](#wire-defaults)
and [dependencies](#dependencies).

The manifest is **frozen**: it lowers to IR units and is content-addressed into
every built version, so a published version carries its own declarations. It
never contains an output path — that is a consumer choice and lives in
`comline.toml`.

## Wire defaults

Both ends of a connection have to frame and encode calls alike, so the
package says how, once:

```idp
wire = { format = "comline.packed@1" envelope = "comline.call@3" }
```

| Key | Values | Default |
| --- | --- | --- |
| `format` | `"comline.packed@1"`, `"json@1"`, `"msgpack@1"` | `"comline.packed@1"`: fixed-width fields with no tags or names — see [`comline.packed@1`](../../reference/wire/formats/comline.packed@1.md) |
| `envelope` | `"comline.call@3"`, `"comline.call@2"`, `"comline.call@1"`, `"jsonrpc@1"` | `"comline.call@3"`: every protocol on a [connection](../idl/protocol.md#calls-in-both-directions), calls addressed by [wire number](../../reference/versioning.md#number) |

Either key can be left out, and so can `wire`: the defaults are what a package
that says nothing gets. The values are strings, quoted.

- **`envelope`** applies to every protocol with no `@envelope` of its own. The
  build writes it into each one, so it's part of the schema, and changing it
  is a major change.

- **Before `comline.call@3` and `comline.handshake@2` were the defaults,** a package that
  said nothing got `comline.call@2` and `comline.handshake@1`. Such a package's first build
  after the change is a wire change, and its next release a breaking one (a
  minor bump in 0.x). To keep the old wire, state it:
  `wire = { envelope = "comline.call@2" }` and `handshake = "comline.handshake@1"`. See
  [Defaults before `comline.handshake@2`](../../reference/wire/handshakes/index.md#defaults-before-comlinehandshake2).

- **`format`** is what the generated code encodes with: Rust's and
  TypeScript's `Format`. Changing it is a major change too.

- **JSON-RPC carries JSON.** A package with a JSON-RPC protocol (through its
  own `@envelope` or through `wire.envelope`) can't declare another `format`;
  that's a build error naming the protocol. Leaving `format` out is fine:
  the default then applies to the other protocols only.

- **A target has to support the format.** TypeScript has no MessagePack codec
  yet, so `comline package build` refuses `msgpack@1` in a package that declares
  TypeScript.

These used to be the consumer's choice, in `comline.toml`'s `default_envelope`.
That key is now an error that hands back the `wire` line to write instead.

## Consumer Side (`comline.toml`)

Where generated code lands, in what layout, for which versions — none of which
belongs to the package author — is set by whoever runs `comline generation`, in a
separate, non-frozen `comline.toml`. See
[Generating code](../codegen/generating-code.md) and the
[`comline.toml` reference](../../reference/package/user-configuration.md).

## Dependencies

A package can import schemas from other packages it declares in `config.idp`:

```idp title="config.idp"
dependencies = {
    shared_types = {
        path = "../shared-types"
    }

    net = {
        version = "1.2.0"
        uri = "https://github.com/acme/net"
        commit = "4f2c9e1"
        hash = "blake3:…"
    }
}
```

The key (`shared_types`, `net`) is a name you choose. What the entry contains
decides where the package comes from:

| Source | Written as | Resolved |
| --- | --- | --- |
| Path | `path` (optional `hash`) | relative to this package's directory |
| Git | `version`, `uri`, `commit` (optional `hash`) | fetched once per pin into the [shared cache](#the-shared-cache), using the `git` binary |
| Registry | `version`, `uri` (optional `hash`, `signature`) | **not supported yet** — there's no registry server, so `comline package check` / `build` reject it |

An entry has one source: a key of another one, such as `uri` next to `path`,
or a key a dependency doesn't take, fails `comline package check` and `comline package build`.

```mermaid
flowchart LR
    E["config.idp<br/>dependencies"] -->|path| L["../shared-types"]
    E -->|"git commit"| G["shared cache"]
    L --> C["compiled under<br/>its own settings"]
    G --> C
    C -->|"hash checked"| U["your schemas<br/>use shared_types::…"]
    C -->|"comline package build"| V[("vendored into<br/>the version")]
```

`comline package check` and `comline package build` resolve every dependency, then compile it
like any other package. Your package uses that compile as it is: a
dependency's schemas aren't compiled again under your settings, its own
package defaults (such as its `handshake`) stay with them, and its warnings
are its authors' and aren't repeated in your build. A git fetch that fails (no network, a commit that
doesn't exist) leaves nothing in the cache, so the next run fetches again and
reports git's own error.

- **Importing.** A dependency's schemas live under the name you gave it:
  `shared_types`'s `src/foo.ids` is imported as `use shared_types::foo::X`. An
  import that matches nothing fails the build
  ([Imports](../idl/use.md#when-nothing-matches)).

- **Their dependencies.** A dependency's own dependencies come with it, so its
  types that use theirs work in your package and in code generated for it.
  Each package is one module however many dependencies reach it: under the
  name you declare it by, or else the first name it's declared by in the
  graph, with the paths that name it renamed to match. You can't import one
  you don't declare yourself; declare it to use it. A schema of yours named
  like one of them is refused.

- **One name, one package.** Schemas refer to each other's types by package
  name, so a name stands for one package across the whole graph. Two
  dependencies that use the same name for different packages (different
  content: another commit, an edited copy) fail the build, naming the chain to
  each. The same package reached twice, under two names, or as a copy with the
  same content elsewhere is fine.

- **Pinning.** `hash` is a blake3 hash over the dependency's compiled schemas.
  If it doesn't match, the build fails. Without one, the build warns and prints
  the hash to pin.

- **Reproducible versions.** Each build vendors the resolved dependencies into
  the version it commits (a `dep_<name>` subtree in `.comline/`), so a version
  can be rebuilt from the store alone.

- **Versioning.** Adding a dependency is a minor bump and removing one is major.
  A dependency present in both versions is diffed like your own schemas, so a
  breaking change in it is a major bump for you and an additive one a minor
  bump.

- **In the editor.** The language server reads the same `dependencies` block,
  but never fetches anything. A path dependency, or a git pin `comline package check`
  has already fetched, is indexed under its name: hover, go-to-definition and
  completion reach into it, and an import that matches nothing gets the build's
  error. A pin that isn't fetched yet gets a warning on its entry in
  `config.idp`, and imports from it aren't checked until it is. More in
  [Dependency packages in the editor](../../design/editor-dependency-packages.md).

`comline deps add` writes an entry for you, after resolving the dependency (a git pin
is fetched), with its `hash` pinned to what it just compiled:

```bash
comline deps add ../shared-types
comline deps add --git https://github.com/acme/net --commit 4f2c9e1 --version 1.2.0
```

The entry is named by the dependency's own `congregation`. The rest of `config.idp`
is left as written. `--no-hash` skips the pin, say for a path dependency you're still
working on.

#### Adding a git dependency

It's somebody else's code, so `comline deps add --git` shows where it comes from and
asks once before adding it:

```text
net comes from a git repository:
  https://github.com/acme/net at 26c69049…
and depends on others:
  dns: https://github.com/acme/dns at 62c65cda… (for net)
Add net to config.idp? [y/N]
```

- **The git dependencies it brings along** are listed too, however deep they are.
- **Without a terminal, as in CI,** nothing is fetched and the command stops (exit `2`),
  unless you pass `--yes`.
- **Nothing asks again after that.** The commit and the `hash` are pinned, and other
  content stops the build. Building a project you cloned doesn't ask either: whoever
  added its dependencies has answered.

### The shared cache

Git dependencies, and packages a consumer's `comline.toml` names by a git
commit, are fetched into one cache shared by every package and consumer on the
machine: `COMLINE_CACHE` when it's set, else `comline` in the platform's cache
directory (`$XDG_CACHE_HOME` or `~/.cache` on Linux, `~/Library/Caches` on
macOS, `%LOCALAPPDATA%` on Windows).

- Each repository is kept once, as a bare repository, so a new pin of one is an
  incremental fetch.
- Each pinned commit is checked out once, whoever asks for it, with no `.git`
  of its own. A checkout that was changed by hand is checked out again, and the
  log says so.
- A git dependency's own git dependencies go to the same cache.
- Path dependencies never go in: they're read where they are.

`comline cache dir` prints where it is, and `comline cache clean` empties it;
everything in it is fetched again when it's next needed.

## CAS (`.comline/`)

After the first `comline package build`, a `.comline/` directory holds the
[content-addressable store](../ir/cas.md) (`objects/`) and the version ref
(`refs/heads/main`). It is the authoritative, append-only history of the
package's versions, and the only copy of it — nothing pushes it anywhere yet.

Commit it. Nothing publishes it yet, so a clone without it starts over with no
recorded versions. [Git dependencies](#dependencies) aren't fetched into it,
but into the [shared cache](#the-shared-cache).

!!! warning
    `comline store reset` starts a new version history: it asks first, then
    moves `.comline/` aside to a backup, which `comline store prune` deletes.
    `comline generation clean` doesn't touch it. See [Versioning rules](../../reference/versioning.md#history-model).

## Publishing

!!! note Planned feature
    It is yet not possible to publish a package since there is no package registry
    or package registry publisher tooling ready yet.

Publishing is not part of the `comline` CLI. It is being built in a companion
tool, `comlinepm` (`ComlineProject` package-management repos), and is only
partly wired up.

A package declares where it can publish in `config.idp`:

```idp title="config.idp"
publish_registries = {
    mainstream = std::publish::MAINSTREAM_REGISTRY
    my_registry  = { uri = "https://example.test/index/" }
    dev_registry = { uri = "local://{{package_path}}/.registry/" }
}
```

Then:

```shell
comlinepm registry login <name>
comlinepm registry publish --registries "mainstream my_registry"
```

`publish` builds the package, then pushes the frozen store to each named
registry. **Status:** a `local://` (directory) registry works — it copies the
frozen project in. A hosted `https://` registry server exists as a stub only;
`logout` and the official `MAINSTREAM_REGISTRY` URL are `todo!()`.
