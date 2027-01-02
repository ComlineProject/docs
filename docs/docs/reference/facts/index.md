# Facts

A **fact** is one thing Comline knows about a part of it, such as a format or a
version of your package. Most facts have a name and a fixed set of values.
For example, `struct_fields = by_name` says that a format writes each field of
a struct with its name.

Comline decides by facts, not by names. Adding an optional field is a minor
change under `json@1` and a major one under `comline.packed@1`. No rule mentions
either format: `json@1` states `unknown_field = ignored`, and
`comline.packed@1` states `unknown_field = rejected`.

## The kinds of facts

| Kind | About | Comes from | Used by |
| --- | --- | --- | --- |
| [Wire profile facts](#wire-profile-facts) | how a format, envelope or handshake behaves | its profile | the build and the version comparison |
| [Compatibility facts](#compatibility-facts) | one version of a package | core, at each build | `comline.handshake@2`, and generated code that calls by number |
| [Handshake input](#handshake-input) | one end of a connection | generated code | the handshake, when the connection opens |
| [Transport facts](#transport-facts) | how a transport carries frames | the transport's page | you, when you choose one |

Facts about the machine your code runs on, such as whether it has atomics, are
[accepted but not built yet](../../proposals/targets.md).

## Wire profile facts

Every format, envelope and handshake that a package can name has a **profile**,
a JSON file that states its facts. Each fact names the
[test vectors](../conformance/wire.md) that prove it.

- The names and values below are fixed by the specification. A profile can't
  add its own.
- A format or an envelope states all of its facts. A handshake can leave some
  out: an agreement then counts as `false`, and `schema_comparison` as
  `whole_schema`.
- A fact never changes within a version. A format that behaves differently is
  a new `@n`.

What each official one states is in
[Official wire profiles](../wire/official-wire-profiles.md). To write a profile of
your own, see [Extending → Wire](../../developer/extending/wire.md#2-write-the-profile).

### Of a format

<!-- format-facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Values |
| --- | --- | --- |
| `struct_fields` | How a struct's fields are written. | `by_position`: back to back, in declaration order<br>`by_name`: each keyed by its name |
| `unknown_field` | What a reader does with a field its type doesn't have. | `rejected`: refuses the value<br>`ignored`: skips the field |
| `missing_optional` | What a reader does when an optional field isn't there. | `rejected`: refuses the value<br>`absent`: reads it as absent |
| `enum_variants` | How an enum's variant is written. | `by_name`: by its name<br>`by_index`: by its position in the declaration |
| `unknown_variant` | What a reader does with a variant its type doesn't have. | `rejected`: refuses the value<br>`tolerated`: reads it without failing |
| `integer_width` | Whether an integer reads into another width. | `by_value`: any width the value fits<br>`exact`: only the width it was written as |
| `output` | The grammar a format writes in, which an envelope's `payload` must take. | `bytes`: bytes in no grammar an envelope reads<br>`json`: JSON text |

<!-- format-facts:end -->

### Of an envelope

<!-- envelope-facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Values |
| --- | --- | --- |
| `calls` | How a request names the function it calls. | `by_index`: by the function's position<br>`by_name`: by the function's name<br>`by_id`: by the protocol's and function's wire numbers |
| `directions` | Whether a frame says if it's a request or a response. | `both`: it does, so calls can go both ways on one transport<br>`one`: it doesn't |
| `errors` | How an error response names its error. | `by_ordinal`: by its position in the declaration<br>`by_name`: by its name |
| `payload` | What an envelope needs of a payload, which a format's `output` must fit. | `opaque`: any bytes, carried as they are<br>`json`: JSON text, written into the frame |
| `protocol` | Whether a request's frame names the protocol it calls into. | `named`: it does, by number or wire id, so several protocols can share one transport<br>`unnamed`: it doesn't: a call names only its function |

<!-- envelope-facts:end -->

### Of a handshake

<!-- handshake-facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Values |
| --- | --- | --- |
| `schema_agreement` | Whether the handshake checks both ends were built from compatible schemas. | `true`: it does, and refuses a peer that wasn't<br>`false`: it doesn't |
| `wire_agreement` | Whether the handshake checks both ends use the same format and envelope. | `true`: it does, and refuses a peer that doesn't<br>`false`: it doesn't |
| `schema_comparison` | What the handshake compares to judge two ends' schemas, which decides whether a change in one protocol can refuse the others: sets of protocols on their own connections need `per_protocol`. A profile that doesn't state it is `whole_schema`, the safe reading: such a handshake can't carry sets. | `per_protocol`: each protocol on its own, by its line and shape, so a protocol that differs is refused and the rest connect<br>`whole_schema`: the whole package at once, by one fingerprint, so any change refuses every protocol |

<!-- handshake-facts:end -->

### What reads them

- **The version comparison** reads `struct_fields`, `unknown_field`,
  `missing_optional`, `enum_variants`, `calls` and `errors`, to decide how big
  a change is ([Rules that depend on the wire](../versioning.md#rules-that-depend-on-the-wire)).
- **The build** reads `output` and `payload` to check that a format fits its
  envelope, and `schema_agreement` and `wire_agreement` to know which
  [guarantees](../../guides/idl/protocol.md#giving-up-a-guarantee) a protocol keeps.

## Compatibility facts

These describe one version of a package: its id, the release each protocol last
broke in, the number of each function, and so on. You don't write them. Core
works them out from the package's history and stores them with each build.

`comline.handshake@2` compares those of both ends to decide if they can talk.
Each one is explained in
[Versioning rules](../versioning.md#compatibility-facts), and
[`comline inspect`](../tools/cli/inspect.md) shows yours.

## Handshake input

The runtimes have a type named `Facts`. It's what generated code gives to a
custom handshake: the schema's fingerprint, and the names of the format and the
envelope. It only matters if you
[write a handshake](../../developer/extending/handshakes.md#what-a-handshake-gets).

## Transport facts

Each [transport's page](../wire/transports/index.md) starts with a table of facts,
such as whether frames can be lost and how large one can be. They're there for
you to read: they have no fixed names, and Comline doesn't check them.
