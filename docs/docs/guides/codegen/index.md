# Code generation

Once a schema is compiled to its [Intermediate Representation](../ir/index.md),
Comline can emit equivalent source code for a target language: the type
definitions for [structures](../idl/structure.md) and [enums](../idl/enum.md),
and an interface per [protocol](../idl/protocol.md). Because generation works from
the IR, it can target [several languages](../../design/codegen-by-language.md) and
[several past versions](../../design/multi-version-generation.md) of the same
schema.

## What Comline aims for

- **Code that reads as if written by hand** in each language: plain structs,
  interfaces and enums, and a trait or interface per protocol, not a generic
  runtime you call through.
- **Never silently wrong.** A feature a generator can't express is refused,
  with an error naming every place the schema uses it, rather than generated
  approximately.
- **A version is a promise.** `rust#1.85.0` means the output builds on Rust
  1.85.0 and every newer toolchain, and `comline package build` checks the promise
  before a version is frozen.
- **The wire doesn't depend on the language.** Code generated for different
  languages, or different language versions, talks to each other.
- **Every claim is proven.** What each generator supports is checked against a
  shared [conformance corpus](../../reference/conformance/generators.md), and
  the tables in the [Languages](../../languages/index.md) pages come from that.

## Using it

`comline generation` is the command; [Generating code](generating-code.md) is the
full guide, [How generation works](how-generation-works.md) follows one run step
by step, and [`comline.toml`](../../reference/package/user-configuration.md) is where a
consumer sets the output location, layout and mode.

Today there are `rust` and `typescript` generators, and both do `code` and
`lib` mode. [Library generation](library-generation.md) covers the modes and
`dylib`, which is still planned.
