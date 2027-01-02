# Envelope & format

[Call systems & serialization](../../guides/runtime/call-system.md)
introduces these as two independent axes — how a call is framed, and how
its payload is serialized. This page is the concrete Rust API for both.

Both are the package's choice, declared once in `config.idp`:

```idp
wire = { format = "comline.packed@1" envelope = "comline.call@2" }
```

Those two values are the defaults, so a package that writes nothing gets
them. See [Wire defaults](../../guides/packages/index.md#wire-defaults).

!!! info
    Envelope and wire format are two independent concerns, which are laid out
    language-agnostically in [Call systems &
    serialization](../../guides/runtime/call-system.md). Read about them first if the
    distinction isn't clear enough, since the per-language pages in this section are
    the concrete API.


## Envelope is a build-time choice

Which envelope the generated code uses is decided when the code is generated,
in which gets decided by order (check [Resolution](../../guides/codegen/resolution.md)
if you don't know how it does it).

Technically its possible to ignore and bypass the generated code and use another envelope,
however so far there is no cases where that is useful (and also is quite error prone).

Official envelopes live in `comline_runtime::contract` and `comline_runtime::envelope`.
If you're wiring up a lockstep `Client` / `Server` by hand instead of through
generated code, pick one explicitly:

```rust
use comline_runtime::client::Client;
use comline_runtime::format::Json;
use comline_runtime::envelope::JsonRpcEnvelope;

let client = Client::connect_with_envelope(transport, Json, JsonRpcEnvelope, IR_HASH)?;
```

`Client::connect` / `Server::new` default to `Call1Envelope`;
`connect_with_envelope` / `with_envelope` take any `F: Envelope`. The runtime
fills the handshake in from the format's and envelope's names; you pass only
the schema's `IR_HASH`.

## The format is the package's `Format`

The generated code names the package's format once:

```rust
/// The package's wire format (`wire.format`).
pub type Format = comline_runtime::format::Packed;
```

It's in `connection.rs` when the package has a [connection](connections.md);
each protocol file re-exports it as `#[doc(hidden)]`. A package of lockstep
protocols only has no `connection.rs`, and each protocol file defines it.

The package's `serve` / `accept` / `connect`, and each lockstep protocol's own
`serve` and `connect`, use it, so there's no format argument to pass:

```rust
let client = MailClient::connect(transport)?;
```

A caller that needs another format for one connection has
`serve_with_format` / `connect_with_format`. The peer has to use the same one.

Three formats implement `comline_runtime::contract::WireFormat`:

| Format | Type | Needs | |
| --- | --- | --- | --- |
| `comline.packed@1` (default) | `format::Packed` | nothing: `no_std`, no allocator | fixed-width fields, no tags or names; see [`comline.packed@1`](../../reference/wire/formats/comline.packed@1.md) |
| `json@1` | `format::Json` | `std` | `serde_json`; readable on the wire |
| `msgpack@1` | `format::MsgPack` | `std` | `rmp-serde`, structs encoded positionally |

`comline.packed@1` and `msgpack@1` are positional: a struct is its fields in
declaration order, with no names. That's why the append-only field discipline
schema evolution already requires (see
[Versioning rules](../../reference/versioning.md)) matters just as much for
the wire as for the frozen IR: inserting a field in the middle would silently
desync two ends on different schema versions.

## Both ends must agree

The [handshake](../../guides/runtime/call-system.md#handshake) checks the
schema fingerprint, the wire format's name, and the envelope's name — and
refuses the connection on any mismatch, before a real call is attempted.
There's no negotiation; both sides are expected to be built from the same
schema, so they get the same `Format`.

## Shipped combinations

Every envelope works with every format the runtime has, except JSON-RPC, which
carries JSON only: a package with a JSON-RPC protocol can't declare another
`wire.format`. What the runtime is proven to speak, feature by feature, is on
the [Rust reference page](../../reference/languages/rust.md#runtime).


## Format

### Fixed arrays over 32 elements

Rust's serde derive only handles arrays up to 32 elements. Longer ones go
through [`serde-big-array`](https://crates.io/crates/serde-big-array):

- As a struct or error field's own type (`hash: u8[64]`), the field gets
  `#[serde(with = "serde_big_array::BigArray")]`. In `lib` mode the generated
  `Cargo.toml` already has `serde-big-array = "0.5"`. In `code` mode the file
  starts with a comment naming that line for you to add.

- Anywhere else, the Rust generator refuses it with an error naming the spot:
  an `optional` field, an element of another array, a function argument or
  return, a `type` alias target. Wrap the array in a struct field instead.
