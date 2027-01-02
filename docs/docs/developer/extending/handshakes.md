# Handshakes

A **handshake** runs on a connection before the first call. Comline's own,
`comline.handshake@1`, has <u>each end</u> send a small frame naming its schema fingerprint,
wire format and envelope, and refuses the peer if they differ. That is right
when Comline talks to Comline. A peer that speaks its own hello, version
negotiation or authentication needs its own handshake, or none.

## Declare and use one

Declare it like any wire entry, as `kind = "handshake"`
([Wire](wire.md#1-declare-it)). Its profile states what
the handshake establishes (see [Giving up guarantees](#giving-up-guarantees)).
A handshake that checks nothing states nothing:

```json
{ "name": "com.acme.hello@1", "kind": "handshake", "facts": {} }
```

A namespaced handshake that nothing declares is a build error. Map the name to
a type per language, as for any wire entry
([Map it to a type](wire.md#5-map-it-to-a-type)). Generated code then
passes that type, instead of `Handshake1`, wherever it opens a
connection or serves one.

## What a handshake gets

Both runtimes hand the handshake the transport and what the generated code
knows, as `Facts`:

| Fact | Rust | TypeScript |
| --- | --- | --- |
| fingerprint of the frozen schema | `ir_hash: u64` | `irHash: bigint` |
| the wire format's name | `wire_format: &str` | `wireFormat: string` |
| the envelope's name | `envelope: &str` | `envelope: string` |
| transport capability bits | `capabilities: u32` | `capabilities?: number` |

In Rust, `Facts` is `#[non_exhaustive]`: more facts will be added, so build one
with `Facts::new`.

## Implementing a Handshake

### In Rust

Implement `Handshake` for a blocking connection and `AsyncHandshake` for an
`AsyncConnection` (the `async` feature). A type can implement both.

```rust
use comline_runtime::contract::{HandshakeCause, RuntimeError};
use comline_runtime::handshake::{Facts, Handshake};
use comline_runtime::transport::Transport;

pub struct Hello;

const REFUSED: RuntimeError = RuntimeError::Handshake { cause: HandshakeCause::Other };

impl Handshake for Hello {
    fn name(&self) -> &str {
        "com.acme.hello@1"
    }

    fn initiate<T: Transport>(&mut self, transport: &mut T, _local: &Facts<'_>)
        -> Result<(), RuntimeError>
    {
        transport.send(b"HELLO")?;
        let mut buf = Vec::new();
        transport.recv(&mut buf)?;
        if buf == b"WELCOME" { Ok(()) } else { Err(REFUSED) }
    }

    fn respond<T: Transport>(&mut self, transport: &mut T, _local: &Facts<'_>)
        -> Result<(), RuntimeError>
    {
        let mut buf = Vec::new();
        transport.recv(&mut buf)?;
        if buf != b"HELLO" {
            return Err(REFUSED);
        }
        transport.send(b"WELCOME")
    }
}
```

- **`name`** is the versioned name. It should match the declared name.
- **`initiate`** runs on the consumer's side and **`respond`** on the
  provider's. For a symmetric handshake, make them the same.
- **Refuse** a peer by returning an error, by convention
  `RuntimeError::Handshake` with `HandshakeCause::Other`.
- **`AsyncHandshake`** has the same three methods as `async fn`s over an
  `AsyncTransport`, whose frames are `Vec<u8>`. Its futures are `Send`.

By hand, pass it in:

| Call | Side |
| --- | --- |
| `Client::connect_with(transport, format, envelope, &mut handshake, ir_hash)` | consumer |
| `Server::serve_with(&mut transport, &mut handshake, ir_hash)` | provider |
| `Connection::connect_with(transport, format, envelope, &mut handshake, ir_hash)` | dial, blocking connection |
| `Connection::accept_with(transport, format, envelope, &mut handshake, ir_hash)` | answer, blocking connection |
| `AsyncConnection::connect_with(..)` and `accept_with(..)` | dial and answer, async connection; `.await` them |

### In TypeScript

A `Handshake` is an interface. Refuse a peer by throwing, by convention
`RuntimeError.handshake()`.

```ts
interface Handshake {
  readonly name: string;
  initiate(transport: Transport, local: Facts): Promise<void>;
  respond(transport: Transport, local: Facts): Promise<void>;
}
```

Pass it as the last argument to `Client.connect` or `Server.serve`, or after the
envelope to `Connection.connect` or `Connection.accept`. Each defaults to
`new Handshake1()`.

## Skipping a handshake

Hand-wired code can skip the handshake at the call site with
`Client::new_unverified` and `Server::serve_unverified` (`Client.unverified`
and `serveUnverified` in TypeScript). They are named so that skipping is as
visible there as in a schema. A skip decided at a call site can leave one peer
handshaking and the other not, so a peer that can't take part is better
declared with `@handshake` in the schema.

## Giving up guarantees

A handshake's profile says what it establishes between two peers:

<!-- handshake-facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Values |
| --- | --- | --- |
| `schema_agreement` | Whether the handshake checks both ends were built from compatible schemas. | `true`: it does, and refuses a peer that wasn't<br>`false`: it doesn't |
| `wire_agreement` | Whether the handshake checks both ends use the same format and envelope. | `true`: it does, and refuses a peer that doesn't<br>`false`: it doesn't |
| `schema_comparison` | What the handshake compares to judge two ends' schemas, which decides whether a change in one protocol can refuse the others: sets of protocols on their own connections need `per_protocol`. A profile that doesn't state it is `whole_schema`, the safe reading: such a handshake can't carry sets. | `per_protocol`: each protocol on its own, by its line and shape, so a protocol that differs is refused and the rest connect<br>`whole_schema`: the whole package at once, by one fingerprint, so any change refuses every protocol |

<!-- handshake-facts:end -->

The two agreements are JSON booleans, and one a profile leaves out counts as
`false`. This is the official `comline.handshake@1` profile:

```json title="comline.handshake@1.json"
{
  "name": "comline.handshake@1",
  "kind": "handshake",
  "facts": {
    "wire_agreement": {
      "value": true,
      "proven_by": [
        "handshake-1/check-agree",
        "handshake-1/check-reject-format",
        "handshake-1/check-reject-envelope"
      ]
    },
    "schema_agreement": {
      "value": true,
      "proven_by": [
        "handshake-1/check-agree",
        "handshake-1/check-reject-ir-hash"
      ]
    },
    "schema_comparison": {
      "value": "whole_schema",
      "proven_by": [
        "handshake-1/check-agree",
        "handshake-1/check-reject-ir-hash"
      ]
    }
  }
}
```

An agreement stated `true` is **proven by vectors**: cases of the decode-only op
`handshake_check`, in the profile's `.vectors.json`. One case is a peer that
agrees, which the handshake accepts. For each thing the fact covers there is
a peer frame that differs in only that, which it refuses: the IR hash for
`schema_agreement`, the format and the envelope for `wire_agreement`. See
the [`handshake_check` op](../../reference/conformance/wire.md#ops). A fact stated
`false` claims nothing, so it names no cases.

A protocol **gives up every agreement its handshake's profile doesn't
establish**:

| Handshake | Gives up |
| --- | --- |
| `comline.handshake@1` | nothing |
| `none` | schema agreement and wire agreement |
| a custom handshake | each fact its profile leaves out or states `false` |

So a custom handshake that states both facts needs no marker, and one that
states only `wire_agreement` gives up schema agreement. The usual
[`@unverified` rules](../../guides/idl/protocol.md#giving-up-a-guarantee) apply: a
missing marker is a build error, a needless one is a warning, and a consumer
accepts the given-up set with `accept_unverified`. Core reads the facts from
the declaration, whether the package or one of its dependencies declares it.
Build output names the cause, for example:

```text
gives up schema agreement (handshake `com.acme.hello@1` doesn't establish it)
```

For a handshake that states nothing, the `@unverified` marker is your word
that something else covers both.

```ids title="giving_up_guarantee.ids"
@handshake = "com.acme.hello@1"
@unverified = "the gateway checks the schema itself in its HELLO reply"
protocol Gateway { /* ... */ }
```

## Becoming official

A handshake becomes official the way every wire entry does
([Becoming official](wire.md#becoming-official)).
