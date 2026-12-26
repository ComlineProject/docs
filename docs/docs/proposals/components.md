# Components: generators as managed tools

Status: **accepted** · decided 2026-12-26, [being built](#rollout) · builds on the
[generator protocol](../reference/generator-protocol.md) and on
[Offline and air-gapped use](offline/index.md)

**The question.** How are generators installed, pinned and shared, so that the
CLI, the language server and any other tool use the same ones, a user can add
their own, and a published package can prove that every language it declares
can be generated?

In short:

1. **A generator is a component:** a WASM file with a name, a version and a
   hash, kept in one store per machine that every tool reads.
2. **`config.idp` names the exact generator** each declared language was proven
   with.
3. **Debug symbols are components too:** optional online, always included on
   every offline route.

## The problem

- **Generators are compiled into each tool.** The CLI, the language server and
  the playground each link the Rust and TypeScript generators at a git rev.
  The revs are meant to match and are kept in step by hand. When they don't,
  the editor and `comline package build` can disagree.
- **The language server links whole generators to read a few tables.** It never
  generates. It reads each one's supported features, version range and
  documentation links.
- **Another generator is only a path.** `generator = "<path>"` in `comline.toml`
  runs a local file. It has no version or hash, and a consumer of the package
  can't tell which program it was.
- **A declared language is a promise nobody else can check.** `rust#1.85.0 = {}`
  says the package generates for Rust 1.85, but not with what. Once packages
  are published, a consumer with another generator, or none, can't rely on it.

## Decided

On 2026-12-26:

1. Generators' facts come from their WASM builds, not from linked crates.
2. The package names its generators' origin, in `config.idp`. A published
   package must, for Comline's own generators too.
3. The frozen entry is the exact generator the package was
   [proven with](#proven-with-and-generated-with). What a consumer runs is a
   separate choice.
4. Component management starts as `comline` subcommands. A separate program,
   as `rustup` is to `cargo`, waits until there are release binaries.
5. Released binaries are stripped. Their symbols aren't installed by default,
   and the offline and air-gapped routes must include them.
6. The Rust and TypeScript generators stop being compiled into the CLI and become
   components like any other. They don't come preinstalled: the CLI
   [offers to install](#when-a-generator-is-missing) the one a package needs.
   This revises
   [Proposal D's decision](codegen-architecture/target-language-plugins.md#the-decision)
   to keep them linked for speed.
7. The command is `comline component`.
8. Generators run in wasmi, an interpreter, inside the CLI. wasmtime becomes an
   optional component, for speed ([The engine](#the-engine)).
9. The CLI converts a request back for a generator that reads an older IR
   format, and refuses what that format can't express
   ([Older IR formats](#older-ir-formats)).

The rest of this page is the accepted plan. Details can still change as each
part is built.

## What a component is

| Kind | Form | One file for every platform |
|---|---|---|
| Generator | `.wasm` (WASI) | yes |
| Documentation renderer | `.wasm` (WASI) | yes |
| Debug symbols of a tool or component | the platform's own format | only for a `.wasm` |

Each has a manifest: its kind, name, version, hash, the hash of its symbols and
of its source archive, and for a generator or renderer its saved description.

**A component's version is the generator's own, not the language's.** One
generator covers a [range of language versions](target-versions.md#choosing-a-generator):
the Rust one takes `rust#1.85.0` and anything later. Generating for several
language versions rarely needs several components.

A local path stays possible in `comline.toml`, for developing a generator. A
package that relies on one can't be published.

### The description is saved at install

A generator already answers
[`Describe`](../reference/generator-protocol.md#describe) with everything the
editor needs. The CLI asks once, in the sandbox, when it installs the component,
and saves the answer beside it.

**The language server reads that file and never runs a generator.** Opening a
project can't execute anything, and the server doesn't need a WASM engine. The
playground, where the language server is itself WASM, is handed the same data.

`Describe` needs two changes first:

- **It has to answer whatever the IR format.** Today a generator refuses any
  request whose IR format isn't its own, `Describe` included, so a manager
  can't ask an incompatible generator what it does accept.
- **It has to state the generator's version.** It gives one for each renderer,
  but none for a generator.

## The store

One store per machine, keyed by hash. It follows the rules of the
[shared cache](offline/supply.md#the-shared-cache): checked on the way in,
mirrors, a read-only layer an organisation can provision. The difference is
that an installed component isn't a cache entry, so pruning the cache never
removes one.

A library crate finds, checks and lists components. Each tool uses it as far as
it needs:

| | Reads the store | Installs | Runs generators |
|---|---|---|---|
| CLI | yes | yes, when the user asks or agrees | yes, sandboxed |
| Language server | yes | never | never |
| Editor extension | through the language server | through the CLI | never |

The commands: `comline component add`, `list`, `update` and `remove`.

### When a generator is missing

A fresh install has no generators, so people get only the languages they use. The
first command that needs one says so and offers it:

```text
$ comline package build
This package generates Rust, and its generator isn't installed.
Install comline/rust 0.1.0 (625 KB)? [Y/n]
```

- **Which version:** the one the package was
  [proven with](#proven-with-and-generated-with), if `config.idp` names one, else
  the newest this CLI can use.
- **`comline package new` asks too,** once a language is picked. `package build`
  and `generation` ask if one is still missing.
- **Nothing is installed unasked.** Without a terminal, as in CI, the command
  stops and prints the `comline component add` line to run.
- **Offline,** the error says how to install from a file or a
  [bundle](offline/supply.md#bundles). A bundle always holds the generators of the
  packages in it.
- **The editor** shows that a declared language's generator is missing, with the
  command. It can't check that language's features until then.

The cost is that the first build needs a network, or a bundle. Until components can
be downloaded and the generators have a release, both stay compiled into the CLI.

The alternatives:

| | First build works offline | Size of the CLI | What's installed is visible |
|---|---|---|---|
| Inside the CLI, copied to the store on first use | yes | both generators, about 1.1 MB of download | no |
| As files beside the CLI | yes, but not after `cargo install` | the same, in more files | partly |
| **Offered when needed (chosen)** | no | none | yes |

## A package names its generators

```text
code_generation = {
    languages = {
        rust#1.85.0 = {
            generator = {
                name = "comline/rust"
                version = "0.3.0"
                hash = "blake3:…"
            }
        }
    }
}
```

- **`comline generation pin` writes the entry,** so nobody copies a hash by
  hand. It runs the installed generator over the package first, and writes the
  entry only if that works. It says so when the new generator supports less than
  the one named before. `comline package build` never edits `config.idp`.
- **Name, version and hash are frozen.** Where to download it from isn't, as for
  [a dependency's sources](offline/supply.md#several-sources-per-dependency).
- **Publishing requires it,** for every declared language, and runs that exact
  generator over the package. A support table that says yes isn't enough.
- **Unpublished, it's optional.** `rust#1.85.0 = {}` keeps working and means the
  installed generator.

Two consequences:

- **The IR gets one optional field.** A frozen language is only a name today.
  The IR format allows a field that's left out when it isn't used, so this needs
  no new format and no [migration step](ir-migrations/index.md). A package that
  names no generator keeps the bytes it has, and an older one reads as unknown.
- **The entry is part of the package's hash,** as declared languages already
  are. Moving to another generator is a new version of the package: a patch,
  because its promises come from its schemas, whichever generator reads them.
  Whoever pins the package by hash then has to pin it again.

### Proven with, and generated with

The frozen entry says what the author proved. It doesn't say what every
consumer has to run, because always running it would cause two problems:

- **Fixes wouldn't arrive.** A generator's bug would stay in every package until
  its author published again.
- **Dependencies could clash.** With [linked dependencies](../reference/package/user-configuration.md#dependencies),
  a package proven with Rust generator 0.3 and another proven with 0.5 give
  crates that may expect different runtimes.

So:

1. **A consumer uses one generator per language for the whole project,**
   dependencies included.
2. **The default is the proven one.** When packages name different versions of the
   same generator, it's the newest version named. When they name different
   generators, the CLI stops and asks. The consumer can always choose another in
   `comline.toml`.
3. **The CLI names each package that isn't proven with the one used.** Its
   guarantee doesn't cover that output.
4. **The registry can add proofs later.** It runs newer generators over published
   packages and records "also proven with 0.3.2", signed and outside the
   package's hash. Nobody has to publish again.

The alternatives:

| | Reproducible | Fixes arrive | Dependencies agree |
|---|---|---|---|
| Exact, and always the one run | yes | no | not always |
| A minimum version | no: it promises versions that didn't exist | yes | yes |
| **Exact as proof, the consumer chooses (chosen)** | yes, with the proven one | yes | yes |

### What the promise also depends on

- **Availability.** The registry keeps every generator version that a published
  package names.
- **Old IR formats.** A generator reads one IR format, so without more a format
  bump would strand the generators older packages name.

### Older IR formats

The CLI converts the request back to the format the generator reads:

- **The conversion exists in part.** Every [migration step](ir-migrations/steps.md)
  already has a tested reverse, written to check migrations. Using it to feed a
  generator needs its own tests.
- **Schemas that use nothing new convert,** and the old generator works as
  before. What the old format can't express is refused by name, never dropped.
- **Not chosen:** generators that each accept several formats, which puts that
  work on everyone who writes one.

### Trust

[Trusting components](component-trust.md) has the full design: who made a
component, levels of trust, and local builds. In short:

- **A published package names only WASM generators,** which run sandboxed. A
  native one stays a consumer's own local choice.
- **Only the user installs a component,** by a command or by answering
  [the CLI's question](#when-a-generator-is-missing). A dependency never does, and
  neither does an editor. The first use of one that isn't Comline's own is accepted
  explicitly, at its hash.
- **The sandbox doesn't make the output safe.** Generated code is still compiled
  and run by the consumer.
  [cli#191](https://github.com/ComlineProject/cli/issues/191) discusses that,
  and stays open.

## Debug symbols

Released tools are stripped, and nothing is lost if their symbols are kept.
Each release builds with line information, splits it into a symbols file per
platform, and ships both. A build ID ties them together.

| | File and line of a panic | Functions and lines in a backtrace |
|---|---|---|
| Today's build | yes | function names only |
| Stripped | yes | no |
| Stripped, with the symbols installed | yes | yes |

This was tried on a small Linux program, where the backtrace picks up a symbols
file placed beside the binary. macOS (dSYM), Windows (PDB) and WASM haven't been
tried.

### On the offline routes

Symbols are optional while they can be fetched later. A sealed network can't
fetch them, so every route into one has to carry them:

| Step | Rule |
|---|---|
| Release | Fails if a tool or component has no symbols file or no source archive. |
| Install, online | Doesn't download symbols, and says how to get them. |
| [`comline fetch`](offline/fetching.md) | Includes the symbols of the tools and components in use. A CI job that only builds can opt out. |
| [`comline bundle export`](offline/supply.md#bundles) | Always includes them. There's no option to leave them out. |
| `comline bundle import` | Refuses a tool whose symbols are missing or don't match. |
| [Mirror](offline/supply.md#mirrors) | Holds both. Installing while offline fails without the symbols. |
| [`comline vendor`](offline/supply.md#vendoring) | If it carries a generator, it carries its symbols. |

**Source goes with them.** Symbols point at files and lines, and a sealed network
can't look the commit up. A bundle holds a source archive per tool and
component, with its Rust dependencies.

### Checksums

Every file that is downloaded or carried has a SHA-256 checksum near it: one beside
each archive, and a list inside each archive covering its files, so a binary, a
`.wasm` or a symbols file can also be checked after it's extracted. Bundles and
mirrors keep them.

A checksum shows that a file arrived whole. The hash in a component's manifest
says which file it has to be, and the [signature](offline/supply.md#tooling-into-the-gap)
who made it.

## Size

Measured on 2026-12-26 on x86-64 Linux, from each repository's `main` before the
CLI moved to wasmi. "As today" here and [below](#speed) is that state.

| CLI | Unstripped | Stripped | Stripped, gzipped |
|---|---|---|---|
| As today | 42.3 MB | 31.2 MB | 11.0 MB |
| Without the built-in generators | 40.5 MB | 29.8 MB | 10.5 MB |
| Without the WASM engine | 23.7 MB | 18.0 MB | 6.8 MB |
| Without either | 22.0 MB | 16.6 MB | 6.3 MB |

| Generator as WASM | Size | Gzipped | Its description |
|---|---|---|---|
| Rust | 2.5 MB | 625 KB | 2.3 KB |
| TypeScript | 1.9 MB | 503 KB | 5.0 KB |

The engine (wasmtime) is 13 MB of the stripped CLI, and the two generators
together 1.4 MB. Making the generators components doesn't shrink the CLI by
itself: where the engine lives does.

Thin link-time optimization, with one codegen unit, takes the CLI without either
from 16.6 to 15.0 MB stripped (6.1 MB gzipped). With the engine it isn't
measured: the machine ran low on memory.

**With wasmi instead,** the release binary CI builds went from 30.9 to 19.5 MB, and
its download from 11.1 to 7.5 MB
([cli#234](https://github.com/ComlineProject/cli/pull/234)).

## Speed

`comline generation` from start to finish, the median of five runs, with the same
generator compiled in and as a `.wasm`. Both write the same files. The small
package is one schema, the large one 40 schemas and 13,000 lines.

| Package | Language | Compiled in | `.wasm`, as today |
|---|---|---|---|
| Small | Rust | 0.03 s | 3.2 s |
| Small | TypeScript | 0.04 s | 2.7 s |
| Large | Rust | 0.8 s | 4.6 s |
| Large | TypeScript | 0.8 s | 3.7 s |

The CLI compiles the `.wasm` again on every run. The same requests, in a minimal
program around each engine, show that this is most of the time:

| Engine | Added to a program | Small, Rust | Large, Rust | Large, TypeScript |
|---|---|---|---|---|
| wasmtime, compiling each run (as today) | 11.4 MB | 3.07 s | 3.19 s | 2.35 s |
| wasmtime, loading a precompiled file | 0.8 MB | 0.02 s | 0.31 s | 0.15 s |
| wasmi, an interpreter | 1.5 MB | 0.13 s | 1.71 s | 0.98 s |

These programs supply the seven system calls the generators use and enforce no
time or memory limits, which a real host has to. The CLI's own host, with its
limits on, was faster than the trial: 0.09, 1.0 and 0.8 seconds for wasmi's row.

## The engine

| | For | Against |
|---|---|---|
| **wasmi in the CLI (decided)** | about an eighth of wasmtime's size, no compile step, one `.wasm` for every platform | a very large package takes a second or two |
| wasmtime, precompiled | the fastest, and the smallest to run | the file is native code for one platform and one wasmtime version, and loading it trusts it completely |
| wasmtime in the CLI, as today | nothing to change | 13 MB, and seconds on every run |

A precompiled file has to be compiled on the user's machine, which needs the
whole of wasmtime, or come signed from Comline, which leaves out everyone else's
generators. That's why wasmtime is the optional component: installed, it compiles
each generator once, on that machine, and keeps the result.

The sandbox doesn't loosen: wasmi gets the same limits on time, memory and output,
and the same absence of files, environment and network. A generator compiled with
SIMD instructions is refused: accepting them adds 1.7 MB and slows every run.

## Rollout

1. **The CLI's release profile:** stripped binaries, with symbols files beside
   them in the release. *Done, [cli#233](https://github.com/ComlineProject/cli/pull/233).*
2. **wasmi in place of wasmtime** in the CLI, for the `.wasm` generators and
   renderers it already runs. *Done, [cli#234](https://github.com/ComlineProject/cli/pull/234).*
3. **`Describe`:** answers for any IR format, and states the generator's version.
   *Done, [generation#231](https://github.com/ComlineProject/generation/pull/231).*
4. **Generator releases:** each language repository publishes its `.wasm`,
   symbols and source archive, signed as the
   [CLI's are to be](https://github.com/ComlineProject/cli/issues/146).
   *Released: `generator-v0.1.0` of the
   [Rust](https://github.com/ComlineProject/comline-rust/releases/tag/generator-v0.1.0)
   and
   [TypeScript](https://github.com/ComlineProject/comline-typescript/releases/tag/generator-v0.1.0)
   generators, attested; the signature waits on that issue.*
5. **The store and the commands,** then the language server and the extension
   reading it in place of linked generators. *In progress:*
      - Done: installing from a file, `list` and `remove`
        ([cli#237](https://github.com/ComlineProject/cli/pull/237)), `generation` and
        `doc` using what's installed
        ([cli#238](https://github.com/ComlineProject/cli/pull/238)), the language
        server reading it
        ([language-server#195](https://github.com/ComlineProject/language-server/pull/195)),
        downloading ([cli#239](https://github.com/ComlineProject/cli/pull/239)),
        offering a missing generator
        ([cli#240](https://github.com/ComlineProject/cli/pull/240)), a CLI with
        none built in ([cli#241](https://github.com/ComlineProject/cli/pull/241)), and a
        language server that links none
        ([language-server#196](https://github.com/ComlineProject/language-server/pull/196)).
      - Next: `update` ([cli#243](https://github.com/ComlineProject/cli/pull/243)), and the extension and the playground on that
        language server
        ([comline-vscode#53](https://github.com/ComlineProject/comline-vscode/pull/53),
        [playground#134](https://github.com/ComlineProject/playground/pull/134)).
6. **The entry in `config.idp`,** and `comline generation pin`. *In progress.*
7. **wasmtime as an optional component.**
8. **Publishing rules and later proofs,** with the registry.

## Open question

Do the CLI and the language server later become managed the same way?
