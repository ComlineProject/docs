# How generation works

This page follows one run of `comline generation` from start to finish: what
happens to your schemas, who does each part, and where each kind of error
comes from. It's for anyone who wants to know what's going on underneath:
people using Comline who hit an error and want to know which step raised it,
and people writing or changing a generator who want to know what their code
receives and what happens to what it returns.

For *how to use* generation, see [Generating code](generating-code.md). For
the exact fields of every message, see the
[generator protocol reference](../../reference/generator-protocol.md).

## The short version

1. The CLI **compiles** your package to its
   [Intermediate Representation](../ir/index.md) (IR).
2. It works out the **targets**: which languages, at which versions, in which
   mode, written where.
3. For each target it **picks a generator**: the one installed for its
   language, or one you named in `comline.toml`.
4. It builds **one request** per target, per package version, holding every
   schema as IR plus everything the generator needs to know.
5. The generator turns that request into **a list of files**. It never
   touches the disk itself.
6. The CLI **checks** that list and **writes** the files where your
   configuration says.

```mermaid
flowchart TD
    A["Your package<br/><code>config.idp</code>, <code>*.ids</code>"] --> B["1. Compile to IR<br/><i>comline-core</i>"]
    T["<code>comline.toml</code>,<br/>env vars, CLI flags"] --> C
    B --> C["2. Work out the targets"]
    C --> D["3. Pick a generator<br/>per target"]
    D --> E["4. Build the request<br/>per target, per version"]
    E --> F["5. Generator<br/>IR in, files out"]
    F --> G["6. Check the files"]
    G --> H["Write to disk"]
```

## Who does what

Generation is split across several pieces, most of them in their own
repositories. Knowing which piece owns a step tells you where to look when
that step goes wrong.

| Piece | What it does | Where it lives |
| --- | --- | --- |
| **comline-core** | Parses and validates your schemas and turns them into IR. Knows nothing about any target language. | [core](https://github.com/ComlineProject/core) |
| **The CLI** | Runs the whole flow: reads configuration, picks generators, builds requests, checks and writes the output. The only piece that touches your files. | [cli](https://github.com/ComlineProject/cli) |
| **comline-codegen** | The contract between the CLI and generators: the request and response types, the registry of generators, and the checks every generator shares. | [generation](https://github.com/ComlineProject/generation) |
| **A generator** | Turns one request into files for one language. A pure function: no disk, no network, no configuration of its own. | its own repository, such as [comline-rust](https://github.com/ComlineProject/comline-rust) or [comline-typescript](https://github.com/ComlineProject/comline-typescript) |
| **The conformance corpus** | A fixed set of sample packages every generator is tested against. Not part of a run, but how a generator proves it behaves. | [generation](https://github.com/ComlineProject/generation) (`conformance/`) |

Dependencies only go one way: core ← comline-codegen ← each generator ← the
CLI. The CLI is the one place they all meet, which is why it's called the
*composition root*.

## Step by step

### 1. Compile the package

The CLI compiles your package exactly as `comline package build` does: it reads
`config.idp`, every schema, and your dependencies (and `std`), checks them, and
produces the IR. Any schema error stops the run here, before any generator is
involved.

Unlike `comline package build`, generation **freezes nothing** and writes nothing to
`.comline/`. You can run it as often as you like.

### 2. Work out the targets

A *target* is one language to generate, with everything needed to generate it.
The CLI builds the list from two sources:

- **Which languages** come from `config.idp`'s `code_generation.languages`,
  which the package author wrote: `rust#1.85.0` means "Rust, building on 1.85.0
  and up". Nothing else adds a language. `[generate] only` or `--target` can
  only narrow the list.
- **How each is generated** comes from your `comline.toml`: output folder,
  layout, mode (`code` or `lib`), which package versions, and per-language
  options. Settings are layered, each overriding the one before:

    ```
    built-in defaults → [generate] → [[generate.target]] → COMLINE_GENERATE_* env → CLI flags
    ```

A `[[generate.target]]` block for a language the package doesn't declare is an
error, not something silently skipped.

### 3. Pick a generator

Each target needs a generator for its language and version. There are two
kinds, and the rest of the flow treats them the same way.

=== "Installed"

    The CLI has no generators built in. Comline's own Rust and TypeScript ones
    are [installed](../../reference/tools/cli/index.md#generators) once per
    machine, and the CLI offers to when one is missing. Each has a **floor**,
    the oldest language version it handles, and handles everything from there
    up.

    A target that names none gets the newest installed one of Comline's for its
    language. Someone else's is used where `comline.toml` names it, or for a
    language Comline has none for.

    Errors at this step: none is installed for the language, the version is
    older than the floor, or it isn't a version number. A version newer than
    the generator has been verified against still generates, with a warning.

=== "A file"

    A target with `generator = "path/to/program"` in `comline.toml` runs that
    program instead: a native executable, or a `.wasm` module run in a
    sandbox, as an installed one is. The CLI first asks it to **describe** itself (which languages and
    versions it handles, which protocol and IR versions it speaks) and refuses
    it if they don't match, naming both sides.

    See [Generators](../../developer/extending/generators.md) for how to write
    and package one.

The CLI also checks that the version you generate for isn't older than one of
your dependencies already needs: if a dependency declares `rust#1.90.0`, your
target can't be `rust#1.85.0`.

### 4. Build the request

For each target, and for each package version it asks for, the CLI builds one
**generate request**. The important parts:

| Part | What it is |
| --- | --- |
| **The schemas** | Every schema in the package, as IR, including your dependencies' and `std`'s, each under its namespace. The generator sees the whole package at once. |
| **The target** | The language and version the package declared (or that you raised it to). |
| **The mode** | `code` (source files to drop into your project) or `lib` (a complete, buildable package with its manifest). |
| **The package** | Its name and version, for the manifest a `lib` build writes. |
| **Wire** | For each format, envelope and handshake the package uses, the type that implements it in this language. |
| **Options** | `external_std`, `async`, `validate_on_decode`: the choices from your `comline.toml`. |
| **Facts** | Wire numbers and other facts from the package's build history, only for protocols that need them (`comline.call@3`, `comline.handshake@2`). |

Two of these deserve a closer look.

**Wire** mappings are filled from, in order: your mapping in `comline.toml`, then
the type suggested by the package that declared the entry. A wire entry the
package uses that ends up with neither is an error *here*, naming the entry
and the language. There's no fallback. See
[Wire](../../developer/extending/wire.md).

**Package versions.** With `package_versions = "latest"` (the default), the
request is built from your working tree. With `"all"` or a list, the CLI reads
each version's IR from `.comline/` and builds one request per version, so old
schemas are generated by today's generator.

### 5. Check what the package uses

Before calling the generator, the CLI compares what the package uses against
what the generator says it supports (its *support table*, the same one shown by
`comline targets --features`):

- A feature the generator **doesn't support** stops generation, with an error
  naming every place it's used. You never get silently wrong code.
- A feature the generator **ignores** is a warning: the output is what it would
  be without it.
- A few other notes, such as an `async` setting that has no effect, show up
  here too.

For an external generator the CLI doesn't know the support table in advance, so
the generator itself is expected to refuse what it can't do.

### 6. Generate

The CLI sends the request to the generator and gets back a list of files, each
a relative path and its contents, plus any warnings.

Every generator gets **the same request through the same protocol**, over stdin
and stdout: Comline's own have no other way in than anyone else's.

A generator only *returns* files. It doesn't decide where they end up on your
disk, and it can't write anywhere.

### 7. Check the files

Before writing anything, the CLI checks the whole response:

- every path is relative and clean: no `..`, no absolute paths, no `\` or `:`;
- the total size is within limits (256 MiB).

**If anything fails, nothing from that response is written.** Built-in
generators go through exactly the same checks as external ones.

### 8. Write the files

Where the files go depends on the mode:

- **`code`**: the generator returns one file per schema, named after the
  schema's namespace. The CLI places each one using your `layout` template,
  e.g. `{{language}}/{{namespace}}.{{ext}}` → `generated/rust/api.rs`.
- **`lib`**: the generator decides the package's internal structure
  (`Cargo.toml`, `src/lib.rs`, …), and the CLI writes it as is under
  `<out>/<language>/`, or straight into `out` with `flatten = true`. `layout`
  doesn't apply.

`--dry-run` goes through every step above for real and only skips this one, so
the tree it prints is exactly what would have been written.

## When something goes wrong

| You see | It came from | Look at |
| --- | --- | --- |
| A schema error with a source snippet | step 1, compiling | your `.ids` / `config.idp` |
| "… which config.idp does not declare", or a `lang_version` below the declared one | step 2, targets | `comline.toml` |
| "no generator for `go`", "older than the … generator handles" | step 3, picking a generator | `config.idp`'s declared version, or `comline component list` |
| "wire entry `…` has no rust mapping" | step 4, the request | `wire` in `comline.toml`, or the package declaring it |
| "the … generator doesn't support …", naming its uses | step 5, or the generator itself | `comline targets --features` |
| An error prefixed with the generator's name | step 6, the generator | the generator's own repository |
| A bad path or output too large | step 7, checking | the generator: it returned something invalid |

## Seeing it for yourself

```bash
comline generation --dry-run --list
```

runs the whole flow without writing anything and prints, per target, which
generator and version were picked and which schema each file came from.

If you're working on a generator, it's tested at two levels:

- **On its own**, in its repository, with `cargo test`. Its main suite runs it
  over the [conformance corpus](../../reference/conformance/generators.md),
  which feeds it ready-made requests, skipping steps 1 to 5, and compares the
  files it returns with expected ones.
- **Through the whole flow**, by pointing a `[[generate.target]]` at its
  built program with `generator = "…"`, or by building the CLI with it
  compiled in.

[Testing a generator](../../developer/extending/testing-generators.md) has
the commands for each.
