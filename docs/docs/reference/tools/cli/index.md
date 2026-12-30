# CLI

`comline` drives the workflow around schemas: scaffold, validate, freeze
versions, compare them, generate code. This page is the quick reference; the
canonical long-form guide — output format, watch mode, completions, editor
integration — lives with the CLI at
[`ComlineProject/cli` → `docs/cli.md`](https://github.com/ComlineProject/cli/blob/main/docs/cli.md).
`comline <cmd> --help` is always authoritative.

## Install

Since it is not published to crates.io yet, you can build from source:

```sh
git clone https://github.com/ComlineProject/cli
cd cli
cargo install --path .
```

## Generators

No generator is built into `comline`. Comline's own, `comline/rust` and
`comline/typescript`, are components: installed once per machine and shared by
every package on it.

- **On a terminal,** `package new`, `package init`, `package build` and
  `generation` offer to install the one that's missing.
- **Without one, as in CI,** nothing is downloaded: `package build` and
  `generation` stop (exit `2`) and print the command to run. Install what the
  package generates first, with a version so that it stays the same one:

    ```sh
    comline component add comline/rust --version 0.1.0
    ```

- **Without a network,** carry over the `.tar.gz` from the generator's
  [release](https://github.com/ComlineProject/comline-rust/releases) and add that
  file. A file can have any name, so it's [unsafe](#unsafe-components) until you
  trust it, at the hash that the release's `.json` states.
- **A package can name the version** it was
  [proven with](../../../guides/codegen/generating-code.md#naming-the-generator).
  `generation` then needs exactly that one, and doesn't use another installed version
  in its place unless `comline.toml` says so.
- **To update** what's installed, run `comline component update`.
- **Someone else's** needs `--from <repository>`, and is
  [unsafe](#unsafe-components) until you trust it.
- **Your own** is [linked](#your-own-builds) from where you build it.

`package build` needs a generator for every language the package declares, since it
[proves each one](../../../guides/codegen/generating-code.md#comline-package-build-proves-every-declaration).
The Markdown and HTML documentation renderers are built in.

### Unsafe components

A component runs in a sandbox, but the code it writes runs in your programs. One that
wasn't downloaded from Comline's repositories can be installed and listed, and nothing
uses it until you trust it:

- **The first use asks,** showing where it's from, its hash and what it generates.
  Type its name to trust exactly that version on this machine, or `once` to use it
  for that command. A new version asks again.
- **Without a terminal, as in CI,** the command stops (exit `2`). Trust the exact file
  first, or pass `--allow-unsafe acme/go` to `generation` or `doc` for one command:

    ```sh
    comline component add acme/go --from https://github.com/acme/comline-go --version 1.2.0
    comline component trust acme/go --hash blake3:…
    ```

- **`comline component untrust acme/go`** takes it back, for every version.
- **In the editor,** a `comline.toml` that uses one has a warning there, with the command
  that trusts it. The editor never runs a component, and doesn't trust one for you.

The design is in [Trusting components](../../../proposals/component-trust.md).

### Your own builds

Working on a generator, link it to where you build it:

```sh
comline component link target/wasm32-wasip1/release/comline-gen-go.wasm --name me/go
```

It's used from there, as you last built it, in place of any installed version of the
same name, and nothing asks about it. `comline component unlink me/go` ends that. The
name can't start with `comline/`.

### Programs a project names

A `comline.toml` can name a generator, or a documentation renderer, by its path.
The project chooses that program, and a native one can do anything you can, so
`comline` asks before running it:

- **Once per project.** The answer is for that path in that project, so rebuilding
  the program doesn't ask again.
- **Without a terminal, as in CI,** the command stops (exit `2`). Pass
  `--allow-unsafe <path>` to allow it for that command.
- **Your answers** are in `comline/trust.json` in your configuration directory:
  `~/.config` on Linux, `~/Library/Application Support` on macOS, `%APPDATA%` on
  Windows. `COMLINE_TRUST` names another file. `comline component untrust <path>` takes one
  back.

## Pipeline

```text
parse → resolve imports → validate → (freeze into .comline/) → (generate code)
```

`package check` stops after validate. `package build` adds the freeze step and
records a version. `generation` also stops after validate — it does **not**
freeze — then writes code. `store diff` reads two frozen versions and reports
what changed.

## Commands

Most commands are in groups (cli#205). `package` (short: `pkg`) has `new`, `init`, `build`, `check` and
`release`; `config` (short: `cfg`) has `init`, `show` and `check`, for `comline.toml`; `deps` has `add`, `accept`,
`pin`, `remove` and `list`; `generation` is itself the command that writes code, and has `clean` beneath it to
remove it; `store` has `status`, `migrate`, `verify`, `prune`, `reset` and `diff`, for the version history in
`.comline/`; `cache` has `dir` and `clean`, for the shared cache git dependencies are fetched into; `trace` has
`run`, `watch`, `serve` and `dashboard`, for [what a running program does](#following-a-program). `comline --help`
lists them under these headings. Run `comline <group> --help` for a group's own synopsis.

| Command | What it does |
| --- | --- |
| `comline package new <name> [--git]` | Scaffold `<name>/` with `config.idp`, `comline.toml`, a sample schema in `src/`, `.gitignore`. `--git` also runs `git init`. |
| `comline package init [--name <name>] [--git]` | Make the current directory a package: what `package new` writes, without overwriting anything that exists (`src/` or `comline.toml` already there is left as it is, and the output says so). Refused if a `config.idp` exists. The name defaults to the directory's. `--git` runs `git init` unless it is already inside a repository. |
| `comline config init [--package <dir> \| --git <uri> [--commit <sha>]]` | Write a `comline.toml`. In a package, its default one, every setting commented out. Anywhere else, a [consumer's](../../package/user-configuration.md), naming the package it generates: `--package`'s directory (`package = "../api"`, written from the file's directory), or a commit of a git repository holding it at its root (`package = { git, commit }`, fetched into the [shared cache](../../../guides/packages/index.md#the-shared-cache) first), or on a terminal asked for. Nothing is written for a package that doesn't resolve, and never over an existing `comline.toml`. A commit is named by its SHA. |
| `comline config show` / `comline config check` | Show which `comline.toml` a run here reads (the nearest one walking up, or `--config`'s), the package it generates, and what each target and `[doc]` resolve to; or check that it parses, its package exists and compiles, and every target resolves. Neither writes anything. |
| `comline deps add <dir>` / `comline deps add --git <uri> --commit <sha> --version <v> [--yes]` | Add a dependency to `config.idp`, named by its own `congregation` and imported as `use <name>::…`: resolved first (a git pin is fetched into the shared cache), then written with its `hash` pinned. `--no-hash` skips the pin. A git dependency is [asked about once](../../../guides/packages/index.md#adding-a-git-dependency); without a terminal it refuses (exit `2`) unless `--yes`. If it has [`@unverified`](../../../guides/idl/protocol.md#giving-up-a-guarantee) protocols, what each gives up, through which chains, is shown and, on a terminal, you're asked to accept it (default no); without a terminal it refuses (exit `2`) unless `--accept-unverified`. |
| `comline deps accept <name>[::<protocol>] [--yes]` | Accept what a dependency's [`@unverified`](../../../guides/idl/protocol.md#giving-up-a-guarantee) protocols give up: shows each one's given-up guarantees and reason, then writes `accept_unverified` into its `config.idp` entry, pinned to the chain to each cause and leaving the rest as written (see [`accept_unverified`](../../package/manifest.md#accepting-a-dependencys-unverified-protocols)). The chains are shown, the new ones first and marked. Only protocols whose entry doesn't already pin exactly their current chains are asked about; one accepted in the older set form is rewritten as pins, and a pin whose chain is no longer given up is dropped. A protocol the build can't judge (more than 256 chains, a dependency whose source it can't see) is refused. On a terminal you're asked (default no); without one it refuses (exit `2`) unless `--yes` (`-y`). |
| `comline deps pin <name> [--commit <sha> --version <v>] [--accept-unverified]` | Re-resolve a dependency whose content changed and rewrite its `hash` to what was just compiled, so the build stops failing on the old pin; an entry without a hash gains one. Nothing is written for a dependency that doesn't resolve, and it says so when the pin is already current. `--commit` with `--version` moves a git dependency to another commit as well. If the new content gives up more through `@unverified` than the entry accepts, including through a new cause behind a guarantee already accepted, it asks as `deps add` does and writes the pins; without a terminal it refuses (exit `2`) unless `--accept-unverified`. |
| `comline deps remove <name> [--dry-run]` | Remove a dependency's entry from `config.idp`, leaving the rest as written. Refused while a schema still imports it (each `use` is listed with its file and line), or when a schema doesn't parse, since then it can't tell. `--dry-run` shows the entry it would remove. A git dependency's checkout stays in the shared cache. |
| `comline deps list [--json]` | List the declared dependencies by name: the source (path, or git URI at its commit and version), the pin (or `unpinned`) and what's accepted of its `@unverified` protocols. Read-only, and nothing is fetched. `--json` prints the same as JSON. |
| `comline package check` | Parse, resolve and validate. No `.comline/` write (git dependencies go to the shared cache), no version bump — safe for editors, hooks, CI. |
| `comline fix [--edition <n>] [--dry-run]` | Apply the fixes Comline attaches to what it reports about the language: add a missing `specification_version` to `config.idp`, and replace each use of a keyword or type the package's [edition](../../versioning.md#editions) deprecates or removes, when it has a replacement; uses without one are listed to change by hand. `--edition <n>` checks and fixes the schemas under edition `n` and moves `config.idp` to it, unless a removed word without a replacement is left (exit `1`). Moving back is refused. `--dry-run` lists the fixes and writes nothing. |
| `comline fmt [<path>...] [--check] [--print-config] [--explain]` | Format `.ids` schemas and `.idp` package configs in place: the project's `config.idp` and every schema below it, or the files and directories given. Hidden directories (`.comline/`, `.git/`), `target/` and `node_modules/` are skipped. Each file is formatted with the nearest `format.idf` or `comline-format.kdl` above it, or the defaults without one. A file is written only when the result keeps its tokens and comments and formatting it again changes nothing; one that doesn't parse is reported and left alone. `--check` writes nothing and fails (exit 1) when a file isn't formatted, for CI. `--print-config` shows the configuration and where each value comes from; `--explain` shows each place a rule or option of it gave way, and why. |
| `comline inspect [--json]` | Show each protocol's format, envelope and handshake, with their parameters and where each came from (`@envelope`/`@handshake`, `config.idp`, or core's default), then every guarantee, held or given up, with the cause, the `@unverified` reason and whether it's accepted. No `.comline/` write. `--json` prints the same as JSON. See [comline inspect](inspect.md). |
| `comline package build [--watch] [--reconcile <hash>]` | Compile, validate, and freeze a build into `.comline/` under a pre-release version (`0.3.0-dev.2`); print the changelog, the bump, and the next release. `--reconcile <hash>` puts a head dropped in a Git merge back beside the current one, so the build [reconciles the two](../../../guides/ir/cas.md); the output says when a build reconciled. A project with [unbounded strings or lists](../../../guides/idl/types.md#every-string-and-list-has-a-maximum) fails with each position listed and the `settings` block to add; on a terminal, the build offers to write it with maxima you type in. Before freezing, proves every declared `code_generation.languages` target against this binary's generators ([Language versions](../../../guides/codegen/generating-code.md#language-versions)). Releasing is `comline package release`. |
| `comline generation` (short: `gen`) `[--target <lang>] [--out <dir>] [--layout <tpl>] [--mode <m>] [--external-std] [--no-external-std] [--dependencies <how>] [--generate-deps] [--dependency-config <dependency>=<file>]... [--validate-on-decode <when>] [--dry-run] [--list] [--watch] [--allow-unsafe <path-or-name>]...` | Validate (no freeze), then write generated code. Wire numbers and the rest of the [facts](../../versioning.md#number) come from the last build when nothing changed since, else are worked out as the next build would assign them, provisional until a release; no build is needed. Location/layout from [`comline.toml`](../../package/user-configuration.md); targets from there or `config.idp`. A target can use an [external generator](../../../developer/extending/generators.md) (`generator = "<path>"`, [asked about once per project](#programs-a-project-names)) and map [wire entries](../../../developer/extending/wire.md#5-map-it-to-a-type). `--dependencies link` generates each dependency as a crate of its own ([`dependencies`](../../package/user-configuration.md#dependencies)); `--generate-deps` generates a linked path dependency's own crate again when it's missing, edited or out of date, instead of stopping; `--dependency-config shared=../shared/comline.async.toml` links a dependency as [a file configuring it](../../package/user-configuration.md#configuring-a-dependency) says, over the target's `dependency.<name>` (repeatable). |
| `comline package release [1.0] [--raise <level> --reason <text>] [--yes]` | Build, then release: create the version from the highest bump since the last release ([builds and releases](../../versioning.md#builds-and-releases)). `--raise patch\|minor\|major` goes higher, with a `--reason` recorded with the release; it never lowers. `1.0` makes a `0.x` package stable after showing what that commits to (its protocols, and what's worth settling first). Raising to major and `1.0` ask on a terminal; without one they refuse (exit `2`) unless `--yes` (`-y`). |
| `comline store diff <old> [<new>]` | Show schema changes between two built versions. Each argument is a version (`0.2.0`), a commit hash (4+ chars), or `HEAD` (`<new>` default). |
| `comline doc [--out <dir>] [--version <v>] [--changelog-from <v>] [--format <f>] [--open] [--allow-unsafe <path-or-name>]...` | Write the package's documentation for every version (each release, dev build and the unreleased working state), each into `<out>/<format>/<version>/` with the changelog from the version before it: Markdown pages (an index, one page per module with its `//!` header, every declaration's `///` docs and each protocol's wire summary, a changelog, an mkdocs/zensical `nav.yml`), `--format html` for a self-contained static site with the same content, a search box, a version picker and a page comparing versions, or `--format json` for the documentation model. Built versions are cached, so a run re-renders only the unreleased state and new versions; `--version` documents one built version. Defaults from [`comline.toml`](../../package/user-configuration.md#doc)'s `[doc]`. `comline doc open [<format>]` (or `--open` after a render) opens the result with the system's default handler, rendering first if it isn't there. No `.comline/` write. See [comline doc](doc.md). |
| `comline conformance --impl <command> [--wire <name>]... [--corpus <dir>] [--timeout <secs>] [--json]` | Run an implementation of the package's wire profiles against their vectors. The wire entries the package declares under [`wire.declares`](../../../developer/extending/wire.md) ship vectors beside their profiles (`profiles/x.vectors.json`); `--impl` is a process speaking the [ops protocol](../../conformance/wire.md#the-ops-protocol), run once with a cleared environment, a time limit (`--timeout`, 60 s) and a capped stdout. `--wire` limits the run to one wire profile (repeatable); `--corpus` runs a copy of the [specification](https://github.com/ComlineProject/specification) instead, which is how the official wire profiles are proven. A failed or unimplemented case, or an unproven profile fact, exits `1`. `--json` prints the report as JSON on stdout instead (nothing else on stdout; the exit code is the same): `format` (`1`), `implementation` (`command` and the `version` it reported, with its `protocol`), `wire` (each with `name`, `kind`, `listed_by_implementation`, `passed`, `total`, `facts` as `{fact, value, proven, reason}` and `cases` as `{id, outcome, detail}` where `outcome` is `pass`, `fail` or `not_implemented`), `totals` (`wire`, `cases`, `passed`, `problems`) and `verdict` (`conforms` or `fails`). See [Wire](../../../developer/extending/wire.md#3-writing-vectors). |
| `comline generation clean [--dry-run] [--target <lang>]` | Remove what `generation` wrote: the whole output root, with anything else that's in it. `--target <lang>` (`-t`) removes only that language's output; a language no target matches is an error, as it is for `generation --target`. Never touches `.comline/`. |
| `comline generation pin [--target <lang>] [--generator <name>[@<version>]] [--dry-run] [--allow-unsafe <name>]...` | Name, in `config.idp`, the generator each declared language was [proven with](../../../guides/codegen/generating-code.md#naming-the-generator). It runs the installed generator over the whole package first, without writing what it generates, and changes `config.idp` only when every language worked. `--target <lang>` (`-t`) pins only that language; `--generator` uses that installed generator, for the languages it generates, in place of the one `generation` would take. It says so when the new generator supports less than the one named before, if that one is still installed. A [linked build](#generators) can't be named, as nobody else can get it. `--dry-run` runs the generators and changes nothing. |
| `comline store <command>` | Look after `.comline/`, the version history, when the [IR format it is stored in](../../../guides/ir/cas.md#the-ir-format-stamp) changes: `status`, `migrate`, `verify`, `prune` and `reset`. **Nothing is deleted or changed unless you run the command that does it.** `package build` and `package release` stop on a store they can't use as it is and name the command that fixes it (exit `2`); on a terminal they ask whether to run `comline store migrate` and go on on a yes, and without one they fail with that message. They never reset and never offer to, and no flag or environment variable makes a command migrate or reset by itself. A migration or a reset keeps the old store as `.comline.format-N.bak/` until `comline store prune`. See [`comline store`](https://github.com/ComlineProject/cli/blob/main/docs/cli.md#comline-store). |
| `comline store status` | Show the IR format `.comline/` is stamped with and the one this comline writes, whether the store can be used as it is or needs `comline store migrate` (or `comline store reset`), each version oldest first (release or build) with the unknowns it records, and the backups beside it. Reads only; a store that needs migrating is reported, not an error. |
| `comline store migrate [--check] [--assume-format <N>] [--map <file>] [--restart]` | Migrate `.comline/` from the format it is stamped with to the one this comline writes, a step at a time: the new store is written beside the old one in `.comline.migrating/`, verified, and swapped in; the old one is kept as `.comline.format-N.bak/`. Running the command is the confirmation, so it doesn't ask. An interrupted migration is finished by running it again; on a store already in the current format it does nothing. `--check` plans the migration and prints it, writing nothing (no lock, no directory), and exits `0` for nothing to do, `2` for would migrate and `3` for would be refused, with the reason, so it works as a CI guard ("the checked-in store is current"); it can't be combined with `--map` or `--restart`. `--assume-format <N>` names the format of a store that has lost its `FORMAT_VERSION` stamp; every object must decode under it. `--map <file>` writes the old and new hash of every commit, one `<old> <new>` line each, oldest first, for anything outside the store that recorded a hash. `--restart` removes a partial `.comline.migrating/` (one that failed verification, or that the store has moved on from) and migrates again. |
| `comline store verify` | Check the store as it is: every object decompresses and matches its hash, every reference resolves, and every version decodes. A damaged store names the file and what to do, and exits `1`; one that can't be used as it is (older, newer or unstamped) exits `2` with the message that names `migrate` or `reset`. A version that decodes but that this comline would encode differently is noted and left alone. With no version history it says so. Reads only. |
| `comline store prune [--force]` | Remove the `.comline.format-N.bak/` backups a migration or a reset left, each only if the store that replaced it passes `comline store verify`; nothing else removes one, however old, and it can't be undone. On a terminal it lists the backups it would remove and asks (default no); without one it refuses (exit `2`) unless `--force`. It also removes `.comline/deps-cache/`, where git dependencies were checked out before the shared cache. With nothing to remove it says so, asks nothing and exits `0`. |
| `comline store reset [--force]` | Move `.comline/` to `.comline.format-N.bak/` and start a new store at the next `package build`: the way on for a store with no path to the current format (an older one nothing migrates, or one with no stamp). Nothing is deleted: the backup keeps every version until `comline store prune`. A store written by a newer comline is never reset. On a terminal it shows exactly what it will do and asks (default no); without one it refuses (exit `2`) unless `--force`. No other command resets a store or offers to. |
| `comline component add <name> [--version <v>] [--from <repository>] [--hash <hash>] [--symbols]` / `comline component add <file> [--name <owner>/<name>] [--hash <hash>] [--symbols <file>]` | Install a [generator](#generators) or a documentation renderer: the newest release this `comline` can use, or exactly `--version`, or a file. `--from` says which repository, for one that isn't Comline's own; it's [unsafe](#unsafe-components) until it's trusted, as is any file. With `--hash`, only that exact file is installed. `--symbols` adds its debug symbols. |
| `comline component update [<name>] [--hash <hash>]` | Install the newest release of every installed component, or of one, with its debug symbols if the installed one has them. Each is looked for where it was downloaded from, and one installed from a file is skipped. A new version of one that isn't Comline's own has to be trusted again. A linked build is skipped. The older version stays installed, since a `comline.toml` can name an exact one; `remove` removes it. |
| `comline component trust <name> [--version <v>] [--hash <hash>]` / `comline component untrust <name>` | Trust one version of an [unsafe component](#unsafe-components) on this machine: you type its name, or `--hash` names the exact file. `untrust` takes back every version, or a [program a project names](#programs-a-project-names) by its path. |
| `comline component link <file> --name <owner>/<name>` / `comline component unlink <name>` | Use [your own build](#your-own-builds) from where it's built, or stop. |
| `comline component list [--json]` / `comline component remove <name> [--version <v>]` | List what's installed or linked, with each one's version, hash and what it generates or renders, and whether it's unsafe, or remove one with its symbols. They're kept in `COMLINE_COMPONENTS`, else the platform's data directory. |
| `comline cache dir` / `comline cache clean` | Print where the [shared cache](../../../guides/packages/index.md#the-shared-cache) git dependencies are fetched into is (`COMLINE_CACHE`, else the platform's cache directory), or remove every repository and checkout in it. Everything in it is fetched again when next needed, so `clean` asks nothing. |
| `comline trace run [--directory <dir>] -- <command>...` | Run a command and show its calls from the first one on, below what it prints. What it starts is followed too, so `cargo run` works. It ends with the command, and with its exit code. See [Following a program](#following-a-program). |
| `comline trace watch [<process>] [--directory <dir>]` | Show a running process's calls as they happen, how often each is made, how long it takes and what fails. Without a process id, the one that records, or the next to start. With the id of one that was killed, the last it recorded. Exits `2` when there's nothing to follow at that id, or several to choose from. |
| `comline trace serve [--listen <address>] [--package <dir>]... [--directory <dir>]` | Offer what every recording program of this user does to [Prometheus](https://prometheus.io), at `/metrics`: calls by outcome, latencies, connections and failures. It listens on `127.0.0.1:10070` unless `--listen` says otherwise; whoever can reach it can read the metrics, which never hold what calls carry. `--package` names a package to take names from (repeatable), the one here by default. The metrics are listed [with the CLI](https://github.com/ComlineProject/cli/blob/main/docs/cli.md#comline-trace-serve). |
| `comline trace dashboard` | Print a [Grafana](https://grafana.com) dashboard for those metrics, as JSON to import. |
| `comline completions <shell>` | Print a completion script to stdout. `bash` `zsh` `fish` `powershell` `elvish`. |
| `comline targets [--features [--json]]` | Print one `language#version` per line to stdout — the token syntax `config.idp`'s `code_generation.languages` expects, at the generator's floor — then the versions it handles and has verified, for every installed generator. Ignores `--path`: it reflects the machine, not a project. `--features` also lists what each generator supports, feature by feature ([Languages](../../languages/index.md)); `--json` prints that as JSON. |

`--out` / `--layout` / `--mode` override one target and need `--target` when
several are configured. `COMLINE_GENERATE_OUT` / `_LAYOUT` / `_MODE` do the same
from the environment, for every target. `--external-std` makes generated code
reference std's own package — `comline_std` for rust, `@comline/std` for
typescript — instead of inlining it, and `--no-external-std` inlines it;
either overrides [`comline.toml`](../../package/user-configuration.md)'s
`[generate] external_std`, which itself defaults to on in `lib` mode and off
in `code` mode. `--validate-on-decode collect|first` overrides
[`[generate] validate_on_decode`](../../package/user-configuration.md#validate_on_decode),
whether decoding runs the schema's `@validators` (also
`COMLINE_GENERATE_VALIDATE_ON_DECODE`). The default is `collect`; turning it
off is a give-up written in `comline.toml` with its reason
(`{ off = "why" }`), and `generation` notes it per target.
Each target's files are drawn as a tree. `--list` prints them one per line
instead, with the schema each came from — and, when several package versions
are generated at once, the version each line belongs to. `--dry-run` writes
nothing and reports either way. Today `rust` and `typescript` are the generators, and both do `code`
and `lib` mode.

## Following a program

`comline trace` shows what a program does on its connections while it runs. The program
only writes to memory it shares; reading, naming and adding up happen in `comline`, so
watching doesn't slow it down. 64-bit Linux only, for now.

**A debug build of a Rust program records by itself** when it's started with
`COMLINE_TRACE`, which `trace run` sets. Its code has to be generated by `comline/rust`
0.3.0 or later.

```sh
comline trace run -- cargo run        # start it and follow it
COMLINE_TRACE=1 ./server              # or start it to be followed,
comline trace watch                   # and follow it from another terminal
```

```text
shop-server · process 4242 · running · 3 connections

  CALL                      RATE      p50      p99  ERRORS  FAILED
  Orders.place  served    120 /s   310 us   2.1 ms       0       0
  Orders.find   served     48 /s    90 us   400 us       0       2
  rates and times are of the last 10 seconds

  12:04:31.207  #3    served  Orders.find       request 42     94 us  ok
  12:04:31.209  #1    served  Orders.place      request 43    1.9 ms  its handler panicked
```

- **A release build** records on the connections that are
  [given `FromEnv`](../../../languages/rust/connections.md#following-a-running-program),
  which costs next to nothing when nobody asks for a trace. In a debug build, that's
  only needed where a connection has an observer of its own.
- **Names come from the package here,** or `--path`'s: the version the program was built
  with, from its history. Without it, calls are shown by their numbers.
- **`COMLINE_TRACE=<absolute path>`** records in that directory, and `--directory` looks
  there. That's for a system service, which has no `XDG_RUNTIME_DIR`. It should be on a
  filesystem in memory, such as under `/run`.
- **`COMLINE_TRACE_NAME`** is what to call the program, when its executable's file name
  says little.
- **`trace run` sends the program's output through a pipe** on a terminal, to draw below
  it, so many programs drop their colors. With `--plain` they keep the terminal, and each
  call is a line on stderr.
- **What calls carry isn't recorded** unless the program's code asks for it, and these
  commands never show it.

The design is in [Observing connections](../../../proposals/observing-connections.md#following-a-running-process).

## Global flags

| Flag | Effect |
| --- | --- |
| `-p`, `--path <DIR>` | Run against `<DIR>` instead of the current directory. |
| `--config <FILE>` | Read this `comline.toml` instead of the nearest one, whatever it's named (`generation`, `doc`, `inspect`, `deps list`, `config`). Conflicts with `--path`. |
| `-v`, `--verbose` (repeatable: `-vv`, `-vvv`) | Raise log verbosity (info / debug / trace) for `comline-core` diagnostics. |
| `-q`, `--quiet` | Only errors. Conflicts with `-v`. |
| `--plain` | No color, symbols, emoji or spinner — for logs and CI. |

`RUST_LOG` overrides the verbosity flags. `NO_COLOR` strips color. stdout is
reserved for output to keep or pipe on (`completions`, `targets` and
`trace watch` write there); everything else goes to stderr.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | success |
| `1` | ran but failed — invalid schema, unresolved `diff` argument, generator or filesystem error |
| `2` | precondition not met — not a Comline project, nothing built yet, `store reset` / `store prune` / a release not confirmed, a store in `.comline/` that can't be used as it is, or unverified protocols not accepted (also `clap` usage errors) |
| `3` | `comline store migrate --check` only: the migration would be refused (`2` there means it would migrate) |
| other | `comline trace run` ends with the code of the command it ran: 128 and the signal's number if it was killed, `127` if there's no such command, `126` if it can't be started |

## Versioning

`package build` bumps the package version automatically by the largest schema change
since the last build. See [Versioning rules](../../versioning.md).
