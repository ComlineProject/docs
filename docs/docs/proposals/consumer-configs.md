# Consumer configs outside the package

Status: **under discussion** · Follows
[Consumer generation configuration](../design/consumer-generation-config.md),
and answers its open *monorepo form* question

**The question:** how two consumers of one package each generate it with
their own settings, when `comline.toml` can only live in the package's own
directory.

Two parts:

1. **A `comline.toml` names the package it configures.** With no `package`
   key, that's the directory it's in, as today. A consumer keeps its own
   file in its own tree.
2. **Workspaces.** A root `comline.toml` that lists its members' files, or
   writes them inline, and runs them together, as a Cargo workspace does.

## The problem

`comline.toml` is the consumer's file: the design record gives `config.idp`
to the package author and `comline.toml` to "whoever runs `generate`". But
`comline generation` only reads `<package>/comline.toml`, so a consumer's
settings have to be written into the author's directory.

With one consumer, usually the author, that goes unnoticed. With two it
doesn't hold. Take a package `api` with a Rust client that wants an async
API and a Rust server that doesn't. Both can be written today, as two
`[[generate.target]]` blocks for `rust`:

```toml
# api/comline.toml
[[generate.target]]
language = "rust"
out      = "../client/src/generated"
async    = true

[[generate.target]]
language = "rust"
out      = "../server/src/generated"
async    = false
```

So the problem isn't that it can't be expressed. The package's file has to
know where every consumer lives and what each one wants. Adding a consumer
means editing the package, moving one means editing the package, and a
consumer in another repository can't do either. And `[generate] async`,
the first key anyone reaches for, sets it for both: that's what a
`[generate]` key is for, but it reads as a bug.

## Part 1: a file names its package

```toml
# client/comline.toml
package = "../api"

[generate]
out   = "src/generated"
async = true
```

```toml
# server/comline.toml
package = "../api"

[generate]
out = "src/generated"
```

**The rule: every `comline.toml` names a package, and one that names none
names `.`.** Every file written so far keeps its meaning. A consumer's file
is the same file with one more key, not a second kind of file.

### What comes from where

| | From |
| --- | --- |
| Declared languages, the `only` and `[[generate.target]]` checks, `lang_version` floors | the named package's `config.idp` |
| Schemas, for `package_versions = "latest"` | the named package's working tree, compiled in memory |
| Schemas, for past versions | the named package's `.comline/`, read-only |
| `out`, `generator`, `dependency.<name>.path`, `[doc] out` | relative to the `comline.toml` they're written in, as today |

Relative paths need no new rule. They're already relative to `comline.toml`,
which is now what puts a consumer's output in the consumer's tree.

### Generation never builds the package

In Comline, `comline package build` doesn't produce a compile artifact. It freezes
the package: compiles it, decides the version bump, and appends a commit to
`.comline/`, the package's authoritative history. Building creates versions,
so only the author builds:

- **Into the package's `.comline/`:** a consumer would be adding versions to
  the author's history.
- **Into a store beside the consumer's `comline.toml`:** every consumer
  would get its own forked history of the same schemas, with version numbers
  the author never released. `{{package_version}}`, a `lib` crate's version
  and a `dylib`'s embedded identity would each disagree with the real one.
- **Into the [shared cache](offline/supply.md#the-shared-cache):** that
  cache holds fetched content keyed by hash, an immutable copy of what
  someone published. Nothing is built there.

Generation doesn't need a build. `latest` compiles the working tree in
memory and writes nothing, which it already does. Past versions read the
package's `.comline/` and don't write to it. A package that has never been
built has no past versions, and asking for one is an error:

```text
error: `../api` has no committed versions: run `comline package build` there first
```

Caching a compiled package by content hash would be a valid optimisation
later. It's a cache, not a build, and nothing here depends on it.

`lib` mode stamping a version from a package with uncommitted schema changes
is the *dirty working tree* question already open in the
[design record](../design/consumer-generation-config.md#still-needs-a-decision-lib_gen-crate-identity-deferred-gated-on-mode-lib).
A consumer file hits it more often, since the author's tree is the
consumer's input. The answer there (a provisional `X.Y.Z-dev`, computed
without committing) applies unchanged.

### No implicit merging

A consumer's file that names `../api` does **not** read
`../api/comline.toml`. Each file says everything about its own run. Layering
the package's file under the consumer's brings back the question this
proposal removes ("why is async on?") and makes a consumer's output depend
on a file it doesn't own. Explicit sharing is part of
[workspaces](#explicit-sharing).

### A dependency's own file

Linking reads a dependency's `comline.toml` in three places: to link a path
dependency to the crate its own target generates (cli#189), to regenerate
that crate when it's out of date, and to generate a linked crate under
`deps/` with the dependency's settings. All three read
`<dependency>/comline.toml`.

That file counts only when it configures the dependency itself: it names no
`package`, or one that is the dependency's own directory. A file there that
names another package belongs to a consumer that happens to live in that
directory, and is treated as absent. Reading it would generate the
dependency with another package's settings, or link it to another package's
crate.

A dependency's crate that a consumer file elsewhere generates isn't found
on its own, since nothing points from the dependency to that file. Point at
it with [`dependency.<name>`](../reference/package/user-configuration.md#dependencies)
(`path = "..."`), as today.

### `[doc]` too

`[doc]` follows the same rule as `[generate]`: it documents the named
package and writes relative to the file. A consumer can want an API's docs
in its own repository as much as its bindings. If documentation were only
the author's concern, its settings would belong in `config.idp`, and they
don't.

### Package sources

`package` takes a path now. It's written so that a source can be added
later without changing its meaning, in the shape `dependency.<name>` already
uses:

```toml
package = "../api"                                   # shorthand for:
package = { path = "../api" }

# A commit of a git repository holding the package at its root (cli#205 §5):
package = { git = "https://github.com/acme/api", commit = "4f2a…" }
# Later, with a registry:
package = { name = "acme/api", version = "0.4" }
```

A git or registry package comes from the shared cache, fetched and checked
against its hash, with its history included. Generation reads it the same
way it reads a path package.

### The CLI

- `comline generation` finds its `comline.toml` by walking up from the
  current directory (or `--path`) to the nearest one, as Cargo finds
  `Cargo.toml`, and follows its `package`. From `client/src/` it finds
  `client/comline.toml`. It stops at the first file found, so in a
  workspace member's directory it runs that member, not the workspace.
- The walk also stops at a directory with a `config.idp` and no
  `comline.toml`: that's a package generated with the defaults, as today.
  So from `api/src/` it runs `api`, not a workspace root above it.
- **`--config <file>`** reads a given file instead, so one directory can hold
  several (`comline.client.toml`, `comline.server.toml`), as CI sometimes
  needs. It conflicts with `--path`.
- `comline generation clean` removes what the file's targets wrote. It now has to read
  the named package's `config.idp`, for the declared languages, rather than
  the file's own directory.
- `comline doc` and `comline inspect` follow `package` the same way.
- `comline package build`, `comline store reset` and everything else that writes a
  package's history keep working on the package directory only. Run in a
  consumer's directory, they say so:

```text
error: `client/` is not a package: its comline.toml generates `../api`; run `comline package build` in `../api`
```

- With neither file found, the commands that read `comline.toml` say both
  ways forward, instead of only offering to scaffold a package:

```text
error: no comline.toml or config.idp in `client/` or above
help: run this in a package's directory or pass `--path <dir>`, or write a
      comline.toml that names the package: package = "<path to it>"
```

- A `package` that names a directory with no `config.idp` is an error on
  the file:

```text
error: `client/comline.toml` names `../api` as its package, which has no config.idp
```

### `--watch`

For a path package, `--watch` watches the `comline.toml` and the package's
`config.idp` and `src/`. Today `watch::run` takes one directory: unchanged,
it would watch `client/` and never see a schema edit in `../api`, which
looks like working until someone notices stale bindings. A git or registry
package doesn't change, so only the file itself is watched.

Path packages are what you use when developing a package and its consumers
together, which is when regenerating on save helps most. It's worth the
small change from one directory to a list.

### The language server

The `comline.toml` analysis (`language-server/src/analysis/comline_toml.rs`)
checks targets against the declared languages. It resolves `package` the
same way the CLI does, and reports a `package` that doesn't resolve, or
resolves to a directory with no `config.idp`, on the key itself.

## Part 2: workspaces

A repository holding a package and its consumers wants to generate them all
at once. A root `comline.toml` lists its members, as Cargo's
`[workspace] members` does:

```toml
# comline.toml, at the repository root
[workspace]
members = ["client", "server", "tools/*"]
exclude = ["tools/scratch"]
```

Each member is a directory holding a `comline.toml`, a complete file
Part 1 already defines. A member doesn't know it's in a workspace and runs
the same way alone.

A member can also be written **inline**, for a consumer with no reason to
keep a file of its own:

```toml
[[workspace.member]]
name    = "bench"
package = "api"

[workspace.member.generate]
out   = "bench/generated"
async = true
```

An inline member is a `comline.toml` written as a table: the same keys,
and its paths resolve relative to the root file, where they're written.
`name` is required, since there's no directory to name it by.

### Running a workspace

- `comline generation` at the root runs every member: listed ones in order,
  then inline ones.
- `--member <name>` runs one (a listed member by its directory, an inline
  one by `name`). Repeatable.
- Run inside a listed member's directory, or below it, it runs that
  member's file, as without a workspace: discovery stops at the nearest
  `comline.toml`. Run the workspace from the root, or with `--path`.
- Every member naming the same package compiles it **once** per run.
- **`--watch` at the root runs one watcher for every member**, and a schema
  edit regenerates every member that names that package. Without a
  workspace, a package with three consumers needs three watchers.

### Shared linked dependencies

> **Provisional.** The options and their trade-offs are open in
> [docs#218](https://github.com/ComlineProject/docs/issues/218). The
> shape below is one of them. The same question for packages outside a
> workspace was raised in
> [generation#193](https://github.com/ComlineProject/generation/issues/193).

With `dependencies = "link"`, each `lib` target generates its dependencies'
crates under its own `out`, in `deps/`. Two members linking `shared` would
get two copies, and their `shared` types wouldn't be the same type. In a
workspace run, each linked dependency is generated **once**, into a
directory of the workspace's:

```toml
[workspace]
members          = ["client", "server"]
dependencies_out = "generated/deps"   # relative to the root file; this is the default
```

Every member linking it depends on that copy, by a path from its own
manifest (`shared = { path = "../../generated/deps/shared" }`).

A copy is shared only when it would come out identical: the same
dependency schemas (by content hash, so two members reaching different
versions of `shared` get one crate each), and the same settings that shape
its output (`language`, `lang_version`, `async`, `external_std`, `wire`,
`validate_on_decode`). Members linking the same schemas with different
settings are an error naming the members and the key, since the copies
couldn't share types anyway. A member that sets
`[generate.target.dependency.<name>]` uses the crate it names and is left
out of the sharing.

Run alone, outside a workspace run, a member keeps generating its own
copy under its `out`, as today.

### The root file

The root is a **virtual** file when it has `[workspace]` and nothing else:
no `package`, `[generate]` or `[doc]`. That's the usual case, a repository
root with no `config.idp`. A root that is also a package carries both, and
runs as a member of its own workspace, as a Cargo root package does.

Errors:

- a listed member with no `comline.toml`
- a member inside another workspace (no nesting)
- two members with the same name, or a listed directory also written inline
- a glob matching nothing (a warning, since `tools/*` may legitimately be
  empty)

### Explicit sharing

Cargo shares workspace settings by opt-in: `[workspace.package]` declares
them, and a member writes `version.workspace = true`. The equivalent here:

```toml
# root
[workspace.generate]
wire = { "com.acme.lines@1" = "acme_lines::LinesEnvelope" }

# client/comline.toml
[generate]
wire.workspace = true
```

A member takes nothing it didn't name, so a member's file still says
everything about its run. **This is left out of the first version**, until
a workspace actually repeats a setting across members. Of the current keys,
`wire` mappings and `external_std` are the likely ones.

### Unlike Cargo

A Cargo workspace shares a `Cargo.lock` and a `target/`, which is why
members must find their root. A Comline workspace shares nothing on disk:
no lock file, no build directory, generation writes nowhere shared. The
workspace is only a list of runs, plus compiling each package once. That's
why a member needs no pointer back to its root, and why the root can be
added or removed without editing any member.

## What changes

| Where | Change |
| --- | --- |
| `comline_codegen::config` | `package`, `[workspace]` (with `dependencies_out`), `[[workspace.member]]`; the JSON Schema with them |
| `comline-codegen-pipeline` | split `work_dir` into the config's directory and the package's: `generate_package` and `generate_into` load the file from one and compile, read history and check targets from the other; [a dependency's own file](#a-dependencys-own-file) in `own_target`, linked crates and regeneration; generating each linked dependency once per workspace run |
| `cli` | finding the file (walking up, `--config`, the errors above) and handing both directories to the pipeline; the same split in `doc`, `clean`, `inspect` and `watch`; `--member`; the "not a package" error in the commands that write history |
| `language-server` | resolve `package`; workspace members |
| Docs | [User configuration](../reference/package/user-configuration.md), [Generating code](../guides/codegen/generating-code.md), the design record's open question |

Part 1 doesn't depend on Part 2 and can land first.

## Decided

- **The key is `package`.** It names what it points at. `source` would read
  better next to `{ git, commit }`, but every other "source" in the docs is a
  dependency's.
- **A git package is `{ git, commit }`** (decided on cli#205, 2026-12-16), as
  the CLI's `--git`/`--commit` flags and `config.idp`'s `commit` spell it, not
  the `{ git, rev }` first sketched here.
- **Discovery walks up to the nearest `comline.toml`** and stops there, or
  at a package with no `comline.toml`. It doesn't keep going to look for a
  workspace root: a Comline workspace shares nothing on disk, so there's
  nothing a member run would gain from it.
- **A dependency's own file counts only when it configures the
  dependency**, so linking never uses a consumer's settings or crate by
  accident.
- **Mismatched settings are an error, not a fallback**, if linked
  dependencies are shared. Whether and how they're shared is open:
  [docs#218](https://github.com/ComlineProject/docs/issues/218).
