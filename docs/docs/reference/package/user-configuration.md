# Package User Configuration (`comline.toml`)

Consumer-owned configuration for `comline generation`: where generated code goes,
in what layout, in what form, and for which package versions. Its `[doc]`
table configures `comline doc`. It is committed,
never frozen, and never part of a published package. With no `comline.toml` (or
an all-commented one) the defaults below apply and targets come from
`config.idp`'s `code_generation.languages`.

For the task-oriented walkthrough see [Generating code](../../guides/codegen/generating-code.md).

## `[generate]`

Defaults for every target.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `out` | string (path) | `"generated"` | Output root, relative to `comline.toml`. |
| `layout` | string (template) | `"{{language}}/{{namespace}}.{{ext}}"` | Path of each generated file under `out`, with `{{variable}}` placeholders; an unknown variable or any other `{{...}}` is an error — see [Layout templates](../../guides/codegen/generating-code.md#layout-templates). |
| `mode` | `"code"` \| `"lib"` \| `"dylib"` | `"code"` | Emit form. `code` and `lib` are implemented for `rust` and `typescript`; `dylib` is planned — see [Library generation](../../guides/codegen/library-generation.md). |
| `package_versions` | `"latest"` \| `"all"` \| list | `"latest"` | Which package versions to emit — see [below](#package_versions). |
| `external_std` | bool | on in `lib`, and in `code` with `dependencies = "link"`; off otherwise | Reference `std` as its own package instead of inlining it — see [below](#external_std). |
| `dependencies` | `"inline"` \| `"link"` | `"inline"` | Generate the package's dependencies into its own output, or link each as a package of its own — see [below](#dependencies). |
| `validate_on_decode` | `"collect"` \| `"first"` \| `{ off = "why" }` | `"collect"` | Whether decoding a value runs its [`@validators`](../../guides/idl/validator.md); off is a give-up with its reason — see [below](#validate_on_decode). |
| `async` | bool | `false` | Generate protocols on a connection for an async driver — see [below](#async). |
| `wire` | table | — | Which type implements each wire entry (format, envelope, handshake) in the generated code — see [below](#wire). |
| `only` | list of strings | — | Generate just these languages, out of the ones `config.idp` declares — see [below](#only). |
| `variants` | table | — | Which [variant](#variants) of each linked dependency to link, by the dependency's name. |

## `[[generate.target]]`

One block per declared language you want to configure. Any key from
`[generate]` may be repeated here to override it for that language only.

A block **configures** a language; it does not choose which languages are
generated. That comes from `config.idp` alone — a declared language with no
block takes the `[generate]` defaults, several blocks for one language give
several outputs, and a block naming a language the congregation doesn't
declare is an error. To generate *fewer* than the package declares, use
[`only`](#only).

| Key | Type | Meaning |
| --- | --- | --- |
| `language` | string | **Required.** Must be one the manifest declares under `code_generation.languages`. |
| `lang_version` | string | Optional; the toolchain version to generate for. Defaults to what `config.idp` declared, and may raise it but never lower it ([Language versions](../../guides/codegen/generating-code.md#language-versions)). |
| `out`, `layout`, `mode`, `package_versions`, `external_std`, `dependencies`, `validate_on_decode`, `async` | — | Per-target override of the `[generate]` value. |
| `generator` | string (path) | A generator outside the CLI, a `.wasm` or a native executable, relative to `comline.toml`'s directory. Unset, the built-in generator for `language` is used. See [below](#generator). |
| `timeout` | integer (seconds) | With `generator` only: how long each call to it may take. At least 1; default 60. |
| `wire` | table | Per-target mapping, over `[generate]`'s, name by name. |
| `flatten` | bool | `lib`/`dylib` only, target-only (no `[generate]` default): write the crate straight into `out` instead of `out/<language>/`. See [below](#flatten). |
| `package_name` | string | `lib`/`dylib` only, target-only: the generated package's name, instead of the package's own. See [below](#package_name). |
| `dependency.<name>` | table | Target-only: an existing package to link the dependency `<name>` to, instead of generating one. See [below](#dependencies). |

```toml
[generate]
out    = "generated"
layout = "{{language}}/{{namespace}}.{{ext}}"

[[generate.target]]
language     = "rust"
lang_version = "1.88.0"
out          = "src/generated"
```

### `generator`

```toml
[[generate.target]]
generator = "tools/comline-gen-go.wasm"
language  = "go"
timeout   = 120
```

Runs a generator that is its own program, speaking the
[generator protocol](../generator-protocol.md). `language` picks among the
languages it offers, and may be left out if it offers one; it must still be one
`config.idp` declares. A `.wasm` runs sandboxed; anything else runs as a native
process, unsandboxed. The limits and path rules are in
[Generators](../../developer/extending/generators.md#limits).

### `wire`

```toml
[generate]
wire = { "com.acme.lines@1" = "acme_lines::LinesEnvelope" }

[[generate.target]]
language = "rust"
wire     = { "com.acme.lines@1" = { type = "acme_lines::LinesEnvelope", package = "acme-lines", version = "0.1" } }
```

Maps a wire entry's name to the type that implements it, in the target's
language. A value is the type alone, or a table with `type` and optionally
`package` and `version`. For each wire entry the package uses, the first of these
that answers wins: this table (the target's over `[generate]`'s), then the
`map` the declaring package suggests in its `config.idp`. A wire entry that
is used and has no mapping is a generation error. See
[Map it to a type](../../developer/extending/wire.md#5-map-it-to-a-type).

### `flatten`

`layout` only governs `code` mode's one-file-per-schema paths — a `lib`-mode
target ignores it entirely (`comline generation` warns if one is set) and
always writes the crate's fixed internal shape (`Cargo.toml`, `src/lib.rs`, a
file per schema under `src/`) rooted at `out/<language>/`, so two `lib`
targets can safely share one `out` without their files colliding.

A target with its own dedicated `out` doesn't need that disambiguation —
`flatten = true` skips it, writing the crate straight into `out`:

```toml
[[generate.target]]
language = "rust"
mode     = "lib"
out      = "../my-rust-crate/"
flatten  = true   # crate lands at out/, not out/rust/
```

Only set this when the target's `out` is exclusively its own — flattening a
shared `out` across more than one `lib` target reintroduces the collision
the default layout avoids.

### `package_name`

A `lib` target's package (a crate's `name`, a `package.json`'s `name`) is
named after the package: its `config.idp` name, with `::` as `-`.
`package_name` names it something else:

```toml
[[generate.target]]
language     = "rust"
mode         = "lib"
async        = true
package_name = "shared-types-async"
```

Set it when two `comline.toml` files generate one package with different
settings and both copies are built together. Cargo holds one package per name
and version in a workspace or a lockfile, so two `shared-types 0.1.0` crates
refuse to resolve side by side, even when a consumer renames one with
`package = "…"`. Copies that are never built together don't need it.

The name is lowercase letters, digits, `-` and `_`, starting with a letter,
so that every generator can use it. It's target-only, with no `[generate]`
default, because one name across several languages is rarely what's meant.
In `code` mode there's no package to name, so `comline generation` warns that
the setting is ignored.

Two such configurations of one package can be declared as its
[variants](#variants), so a package linking it can choose which one it links.

A package that [links](#dependencies) a path dependency's own crate reads the
name from the dependency's `comline.toml`, or from the file of the variant
chosen of it. A crate you point at with
`dependency.<name>` names its package with `package`, as any crate whose name
isn't the dependency's does. A crate generated for a dependency under `deps/`
keeps the dependency's own name, whatever its `package_name`.

### `external_std`

Comline's standard library is implicitly available to every package, so
`std/http` and `std/validators` are part of every generation request. This
decides whether their code is **copied into** your generated output or
**referenced** from std's own pre-generated package:

| Language | Package |
| --- | --- |
| `rust` | `comline_std` (a crate, pinned by git rev) |
| `typescript` | `@comline/std` (an npm package, by semver range) |

It defaults to on in `lib` mode — a buildable package should depend on std
rather than vendor it — and off in `code` mode, which has no manifest to
declare a dependency in. In `code` mode with it on, the generated file names
what to install in a comment at the top.

With [`dependencies = "link"`](#dependencies) it defaults to on in `code` mode
too: the linked crates are `lib` crates referencing `comline_std`, and the
package shares their types, `std`'s among them. Its files already name each
linked crate to add in a comment; `comline_std` is one more. Set it off and the
run is refused, naming the difference, as a package and a crate it links
can't hold two copies of `std`.

`--external-std` and `--no-external-std` override it for one run.

Neither package is published yet, so a `lib` target that references one needs
it linked locally (`npm link`, a path override) until that changes — which is
already true of `@comline/runtime` for any package with a protocol.

### `dependencies`

A package's dependencies are part of its generation request: each one's
schemas, under the name `config.idp` gives it. This decides what becomes of
them.

- **`inline`** (the default): they're generated into the package's own
  output, as modules under the dependency's name (`crate::shared::geo::Point`).
  Every package that uses a dependency gets its own copy of its types.
- **`link`**: each is a package of its own, which the output depends on and
  names its types from (`::shared::geo::Point`). Two packages that link the
  same dependency share its types.

Linking is Rust only for now; the TypeScript generator refuses it
([generation#175](https://github.com/ComlineProject/generation/issues/175)).

Linked, each dependency is one of three crates, in this order:

1. **The crate you give it**, from the target's `dependency.<name>` (below).
2. **A path dependency's own crate**, when its own `comline.toml` (or, when
   one is chosen, its [variant](#variants)'s file) has a target for the
   language that a package can link: `mode = "lib"`, `dependencies = "link"`,
   and the latest version only. Two such targets in that file are refused,
   naming each, as the package's code is generated against only one of them:
   keep one, and declare the others as variants. The package links the crate
   where that target generates it, so every package that depends on it shares
   one crate:

   ```toml
   [dependencies]
   shared = { path = "../../../shared/generated/rust" }
   ```

   That crate isn't generated again; it's checked against the
   `.comline-generated.toml` its own generation wrote beside it. A crate that
   hasn't been generated, has a file edited since, or was generated from
   schemas that have changed since stops the run, naming the dependency and
   what to do: run `comline generation` in the dependency's directory, or
   pass `--generate-deps` to generate it again, in place, in the same run.
3. **Otherwise, a crate generated for it**, as a `lib` crate of the
   dependency's working tree, under `deps/` beside the package's own:
   `out/rust/deps/<package>/` for a `lib` target. A path dependency without a
   target of its own gets a warning: its copy's types won't match another
   package's copy. A dependency's own dependencies are linked the same way, in
   the same `deps/`, each package once. The package's `Cargo.toml` depends on
   each by path:

   ```toml
   [dependencies]
   shared = { path = "deps/shared" }
   ```

A copy under `deps/` that an earlier run left and this one doesn't generate
(say, of a dependency that now links its own crate) is removed when its
`.comline-generated.toml` says nothing in it changed since; an edited one is
left, with a warning. `--dry-run` lists what would be removed.

The same package reached from two directories (one dependency's `shared` by
path, another's from a vendored copy) is generated once when both generate
the same files byte for byte, and refused when they don't: one crate name
can't be two crates. A crate two of the package's own dependency names reach
is called by the first of them, as a manifest can't depend on one package
under two names.

To link a dependency to a crate you already have instead, point at it from the
target, by the dependency's name, with `path` (relative to `comline.toml`) or
`git` and `rev`, and `package` when the crate's name isn't the dependency's:

```toml
[[generate.target]]
language     = "rust"
mode         = "lib"
dependencies = "link"

[generate.target.dependency.shared]
package = "shared-rs"
path    = "../shared-rs"
```

Every file that names a linked dependency's types checks, as it compiles, that
the dependency's crate was generated from the same schemas the package was
built against. A crate of another version fails the build naming the schema:

```text
error[E0080]: evaluation panicked: `shared` was generated from another version of its schema `geo`: generate it again
```

In `code` mode there's no manifest to add the dependency to: the generated
file names it in a comment at the top, as it does for `comline_std`.

`--dependencies link` (or `inline`) overrides it for one run.

With [`package_versions`](#package_versions) selecting built versions, each
version links the dependency it was built against. A version whose copy of a
dependency has the working tree's schemas links the crate above. An older one
links a copy of the dependency as its build with those schemas had it (its
version and wire numbers too), generated under `deps/<package>-<hash>/`, where
`<hash>` is 8 hex digits of a hash of what it generates. Its code calls it by a
name of its own, which a `code` mode file's comment gives:

```toml
shared_4b18f385 = { package = "shared-4b18f385", path = "generated/rust/deps/shared-4b18f385" }
```

Versions built against the same build of a dependency share one copy. When no
build in the dependency's history has the schemas an older version was built
against (it was never built, or it's a git checkout without its
`.comline/`), that version is refused; generate it with `inline`. So is an
older version with another copy of a dependency linked to a crate you give it,
which can only be one of them.

### `variants`

A package can be generated in more than one way, say a plain crate and an
`async` one under another [`package_name`](#package_name). Each is a separate
package, and a package that [links](#dependencies) it is generated against
one of them: its types are that one's, and another's don't fit, as Rust takes
two crates' `Point` for two types. Variants say which.

A package declares its other configurations in its own `comline.toml`, under
`[variants]`: a name, and a file configuring the same package, relative to
`comline.toml`. The `comline.toml` itself is the variant `default`.

```toml
# shared/comline.toml
[[generate.target]]
language     = "rust"
mode         = "lib"
dependencies = "link"

[variants]
async = "comline.async.toml"
```

```toml
# shared/comline.async.toml
[[generate.target]]
language     = "rust"
mode         = "lib"
dependencies = "link"
async        = true
out          = "generated/async"
package_name = "shared-async"
```

Each variant is generated on its own, `comline generation --config
comline.async.toml` for this one. A variant's name is lowercase letters,
digits, `-` and `_`, starting with a letter, and not `default`. A variant's
file configures the package `comline.toml` is in, and declares no variants
of its own.

Every configuration of the package that a package could link (a target with
`mode = "lib"`, `dependencies = "link"` and the latest version only) has to be
declared. A package linking it refuses to generate when another file in the
package's directory configures it with such a target and isn't under
`[variants]`, as it couldn't choose that one:

```text
dependency `shared`'s `comline.async.toml` configures it too, with a `rust` target a package can link, and its comline.toml doesn't declare it under `[variants]` ...
```

Files that aren't a `comline.toml` (a `Cargo.toml`), configure another package,
or have nothing a package could link don't count, and neither does a file the
generation names (below). A file configuring the package in another directory
can't be found from the package, so it's linked only when named.

A package linking it chooses one under `[generate.variants]`, by the name its
`config.idp` gives the dependency, or with `--variant shared=async` for one
run. A dependency that declares variants always needs one chosen, `default`
included, by name: the package's code is generated against one of them, and
which is never left to a default. A dependency without `[variants]` needs
none.

```toml
# app/comline.toml
[generate.variants]
shared = "async"
```

A configuration doesn't have to be declared by the dependency, or be in its
directory: one written anywhere, say in your own tree with `package =
"../shared"`, is chosen by naming its file. A value ending in `.toml` is a file,
relative to the `comline.toml` it's written in (or, with `--variant`, to the
current directory); a variant's name can't end in `.toml`, so the two don't
clash:

```toml
# app/comline.toml
[generate.variants]
shared = "generation/comline.shared-async.toml"
```

The file has to configure that package and declare no variants of its own.
Naming a declared variant's file is the same as choosing that variant.

The dependency is then linked as that variant everywhere: its own crate
(`generated/async/rust`, named `shared-async`), a crate generated for it under
`deps/` from the variant's file, and `--generate-deps` generating it again.

A generation links one variant of each package, across the whole dependency
graph: a name `config.idp` gives a dependency is one package wherever it's
reached. Before linking anything, each package's chosen variant is read, and
one that chooses differently for its own dependencies than the generation
does is refused, as its crate and the package's would use two crates of the
same package:

```text
dependency `shared` (variant `default`) links `base` as its variant `async`, and this generation links `default` ...
```

Choose the same in both, here `base = "async"`. A variant a package doesn't
declare, and a dependency that isn't in the graph, are refused too. A crate
given with `dependency.<name>` is linked as it is: no variant is needed of
that dependency, and it and the packages under it aren't checked.

### `validate_on_decode`

Generated code always carries a schema's [`@validators`](../../guides/idl/validator.md)
checks as `validate()` / `validate_first()`, for you to call. This decides
whether **decoding** calls them too:

| Value | Decoding a value that fails its checks |
| --- | --- |
| `"collect"` (the default) | fails, with every failed check |
| `"first"` | fails, with the first failed check |
| `{ off = "why" }` | succeeds; nothing runs until you call `validate()` |

Validators are enforced by default: a schema's checks hold wherever its values
are decoded. Choosing between `collect` and `first` is yours rather than the
schema's: a form that wants every problem at once and a hot path that wants to
stop early want different things from the same type. A provider also refuses a
call whose arguments fail their checks, the same way it refuses arguments that
don't decode.

Not running them is a **give-up**, like [`@unverified`](../../guides/idl/protocol.md),
and it carries its reason:

```toml
[generate]
validate_on_decode = { off = "the gateway validates every request first" }
```

A bare `"off"` is refused, with that fix. `comline generation` notes each target
that gives it up, with the reason, and `comline inspect` lists it after the
protocols (`--json`: `validate_on_decode_given_up`).

Today only the `rust` generator runs validators; `typescript` ignores this.
`--validate-on-decode collect|first` and `COMLINE_GENERATE_VALIDATE_ON_DECODE`
override it for one run; turning it off is written in `comline.toml`, where
its reason is kept.

### `async`

A protocol on a [connection](../../guides/idl/protocol.md#calls-in-both-directions)
is generated for a blocking driver by default. `async = true` generates it for
an async one instead:

- **`rust`:** async handlers, `<Proto>AsyncDispatcher` and `<Proto>AsyncSender`,
  and an async package `serve` / `accept` / `connect`, for the runtime's
  `AsyncConnection` on any executor — see
  [Rust connections](../../languages/rust/connections.md#async). A `lib`
  package turns on the runtime's `async` feature.
- **`typescript`:** nothing changes; its handlers and senders return Promises
  either way.

Every protocol is on a connection unless it's lockstep (the `comline.call@1`
envelope, or JSON-RPC with no client-provided protocol); those are the same
either way, and `comline generation` warns when `async = true` changes nothing. Like
`external_std`, it's a consumer's choice: the same package can be generated
async for one application and blocking for another.

### `only`

Generate a subset of the languages `config.idp` declares, for a checkout that
doesn't need all of them:

```toml
[generate]
only = ["rust"]
```

A name the congregation doesn't declare is an error, so a typo fails loudly
instead of quietly generating nothing. `--target` narrows a single run the
same way.

This is also the escape hatch when a declared language has no generator in
your `comline` build: declaring a language means you mean it, so a missing
generator is an error rather than a silent skip, and `only` is how you say
you want fewer.

## `[doc]`

Settings for [`comline doc`](../tools/cli/doc.md). Each key but `renderer`,
`timeout` and `links` has a flag that overrides it.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `out` | string (path) | `"docs/api"` | Output directory, relative to `comline.toml`. `--out` overrides it. |
| `formats` | array of strings | `["markdown"]` | What to write, each into `<out>/<format>/` in one run: `markdown` (pages), `html` (a static site), `json` (the documentation model, `model.json`), or another renderer id `renderer` offers. `--format` overrides it. Replaces `format`, which is no longer accepted. |
| `versions` | `"all"` or table | `"all"` | Which versions to document. `"all"`: every release, every dev build and the unreleased working state. A table trims the list, and its keys combine, applied in this order: `releases_only = true` keeps releases alone (no dev builds, no unreleased state), `since = "0.3.0"` keeps that version and newer, `last = N` keeps the newest N (the unreleased state counts as one). `--version` documents one version instead. |
| `renderer` | string (path) | — | A renderer outside `comline`: a `.wasm` (run sandboxed under wasmtime) or an executable, relative to `comline.toml`'s directory. Run exactly like an external [`generator`](#generator). Unset, the built-in renderer for each format is used. |
| `timeout` | integer (seconds, ≥ 1) | `60` | The wall-time limit for each call to `renderer`. |
| `links` | table | — | Where each dependency's docs live, by the name the package gives it (or `std`): a base URL. A type from a dependency listed here links to `<base>/<module>/#<anchor>`; one that isn't is plain text. |
| `changelog_from` | string | — | With `--version`: add a changelog from this built version (a version or commit hash) to the documented one. `--changelog-from` overrides it. Every version already carries the changelog from the one before it, so a run without `--version` ignores it, with a warning. |

```toml
[doc]
out = "site/docs/api"
formats = ["html", "markdown"]
versions = { since = "0.3.0", last = 10 }
links = { std = "https://example.com/std" }
```

## Layout variables

| Variable | Value |
| --- | --- |
| `{{language}}` | target language, e.g. `rust` |
| `{{namespace}}` | the schema's namespace, `/`-joined |
| `{{ext}}` | the generator's file extension, e.g. `rs` |
| `{{lang_version}}` | the declared language / toolchain version |
| `{{spec_version}}` | the manifest's `specification_version` |
| `{{package_version}}` | the package version being generated (see below) |

## `package_versions`

| Value | Effect |
| --- | --- |
| `"latest"` (default) | The working tree only. No `.comline/` read. `{{package_version}}` is the last committed version (empty if never built). |
| `"all"` | Every release in the project's history (not the builds between them). |
| `["0.3.0", "0.4.0"]` | Exactly those versions: releases, builds (`0.3.0-dev.2`) or commit hashes. |

Anything but `"latest"` reads the content-addressable store, so the project must
have been built at least once. Selecting more than one version **requires**
`{{package_version}}` in `layout` — otherwise every version writes to the same
paths. Linked, each version links the dependency it was built against (see
[`dependencies`](#dependencies)). Old schemas are emitted with the *current*
generator.

```toml
[generate]
package_versions = "all"
layout           = "{{language}}/{{package_version}}/{{namespace}}.{{ext}}"
```

## `default_envelope` (moved)

The envelope is part of the schema, since both ends have to agree on it, so it
moved to the package: `config.idp`'s `wire = { envelope = "..." }`
([Wire defaults](../../guides/packages/index.md#wire-defaults)). A
`default_envelope`, in `[generate]` or in a target, is an error that names the
line to write there instead:

```text
`default_envelope` moved from comline.toml to config.idp
  help: drop it here, and declare the package's envelope in config.idp:
      wire = { envelope = "jsonrpc@1" }
  Protocols with no `@envelope` default to `comline.call@3` without it.
```

## Precedence

Lowest to highest, applied field by field:

```
built-in defaults → [generate] → [[generate.target]] → COMLINE_GENERATE_* env → CLI flags
```

- `COMLINE_GENERATE_OUT` / `COMLINE_GENERATE_LAYOUT` / `COMLINE_GENERATE_MODE` /
  `COMLINE_GENERATE_DEPENDENCIES` — apply to **every** target (a CI global).
  Empty values are ignored.
- `--out` / `--layout` / `--mode` / `--dependencies` — apply to **one** target
  and need `--target` when more than one is configured.
- `--variant <dependency>=<variant>` — over `[generate.variants]`, dependency
  by dependency, for the whole generation.

## Editor support

`comline.toml` has a JSON Schema, served at
`https://comlineproject.github.io/docs/schemas/comline-toml/0.x.json`. With it an
editor completes keys, checks values, and shows each key's description on hover.
`comline new` writes the pointer as the first line of the file:

```toml
#:schema https://comlineproject.github.io/docs/schemas/comline-toml/0.x.json
```

In VS Code, the [Comline extension](https://github.com/ComlineProject/comline-vscode)
gives `comline.toml` its own language, and the Comline language server checks it
against the package next to it, with or without the line. On top of the schema's
checks it reports:

- a `language` that `config.idp` doesn't declare;
- a version no built-in generator handles;
- a `wire` key that no package in view declares;
- a wire entry the package uses but leaves unmapped;
- a `generator` path that isn't a file.

It completes `language` from `config.idp` and `wire` keys from their
declarations, and its quick fixes correct a misspelt key or value, or declare a
missing language in `config.idp`. It never runs a generator.

In other editors, any TOML language server that reads the `#:schema` directive
picks the schema up, such as [Taplo](https://taplo.tamasfe.dev/).
