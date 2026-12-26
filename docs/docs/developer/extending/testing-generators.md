# Testing a generator

How to run a generator while you work on it: an official one you're changing,
or one you're writing. There are three ways, from quickest to closest to what
users get. Each one exercises a different part of
[the generation flow](../../guides/codegen/how-generation-works.md).

| Way | Needs | Exercises |
| --- | --- | --- |
| [Its test suite](#1-its-test-suite) | the generator's repository | the generator alone, on every fixture of the corpus |
| [As an external generator](#2-on-a-real-package-as-an-external-generator) | a built binary and a package | the whole flow, through the protocol, with your CLI as it is |
| [Installed as a component](#3-installed-as-a-component) | a `.wasm` build | the whole flow, exactly as users get it |

The commands below use the Rust generator,
[comline-rust](https://github.com/ComlineProject/comline-rust).
[comline-typescript](https://github.com/ComlineProject/comline-typescript) is
the same with its own names.

## 1. Its test suite

A generator is tested in its own repository, not in the generation
repository. From the generator's repository:

```sh
cargo test -p comline-codegen-rust                                          # everything
cargo test -p comline-codegen-rust --test conformance                       # just the corpus
CONFORMANCE_BLESS=1 cargo test -p comline-codegen-rust --test conformance   # accept new output
```

The conformance suite feeds the generator every fixture in the
[conformance corpus](../../reference/conformance/generators.md) as a ready-made
request. No CLI and no schema files are involved: each fixture is already IR.
It then checks that:

- what the generator returns matches the expected files (*goldens*) under its
  `codegen/tests/golden/`, at each of its version boundaries;
- every claim in its support table holds: a supported feature generates, an
  unsupported one is refused naming the feature;
- its `comline-gen-rust` binary answers the same over the protocol as calling
  it directly.

A golden is a snapshot of what the generator does *now*, not what it should
do. When you change the output on purpose, re-run with `CONFORMANCE_BLESS=1`
and read the diff in the goldens as part of your change. The same run
regenerates the generator's `FEATURES.md` and `features.json`.

A new generator wires the suite up in a few lines; see the generation
repository's
[`conformance/README.md`](https://github.com/ComlineProject/generation/blob/master/conformance/README.md).

## 2. On a real package, as an external generator

No CLI rebuild is needed. Build the generator's binary:

```sh
cargo build -p comline-codegen-rust --bin comline-gen-rust
```

Then, in a package that declares the language in its `config.idp`, point a
target at it in `comline.toml`. The path is relative to `comline.toml`:

```toml title="comline.toml"
[[generate.target]]
language  = "rust"
generator = "../comline-rust/target/debug/comline-gen-rust"
```

and generate:

```sh
comline generation --dry-run --list   # see what would be written, and from which schema
comline generation                    # write it
```

The first run asks whether this project may run that program. Rebuilding it doesn't
ask again. In a script, pass `--allow-unsafe <path>`.

The CLI talks to the binary over the
[generator protocol](../../reference/generator-protocol.md), exactly as it
would to a third-party generator. See [Generators](generators.md#use-one) for
the other target options, such as `timeout`.

!!! tip "A new language"
    This works for a language Comline has no generator for, but only for
    `comline generation`: `comline package build` checks what a package declares
    against the installed generators.
    [Install yours](#3-installed-as-a-component) under a name of your own, like
    `acme/go`, and it checks against that.

## 3. Installed as a component

This is how users run it: a `.wasm`, sandboxed, used by every target that names no
generator. Build it for `wasm32-wasip1`:

```sh
rustup target add wasm32-wasip1
cargo build --release -p comline-codegen-rust --bin comline-gen-rust --target wasm32-wasip1
```

and install it in a store of its own, so the generators you use every day stay as
they are:

```sh
export COMLINE_COMPONENTS="$PWD/target/components"
comline component add target/wasm32-wasip1/release/comline-gen-rust.wasm --name comline/rust
```

In the same shell, `comline package build` and `comline generation` now use it in
any package.

After rebuilding, remove it before adding it again: another file with the same name
and version is refused.

```sh
comline component remove comline/rust
```

The generator and the CLI have to share a protocol version and an IR format. When
they don't, `component add` refuses the file and says which each has.
