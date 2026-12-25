# Envelope & format

[Call systems & serialization](../../guides/runtime/call-system.md) covers
the concept; this is the concrete TypeScript API. Both axes are the package's
choice, from `config.idp`'s `wire` key — see
[Wire defaults](../../guides/packages/index.md#wire-defaults).

## Envelope

All four envelopes are implemented and wire-compatible with the Rust runtime:
`Call3Envelope` (`comline.call@3`, the default, for
[connections](connections.md), calls by wire number), `Call2Envelope`
(`comline.call@2`, calls by position), `Call1Envelope` (the lockstep
`comline.call@1`) and `JsonRpcEnvelope`. Which one generated code uses is decided at
generation time: the protocol's `@envelope` annotation, else the package's
`wire.envelope`, else `comline.call@3` — exactly as on the
[Rust page](../rust/envelope-and-format.md).

A lockstep `<Proto>Client` / `serve<Proto>` takes an optional `envelope`
argument if you want to override it when wiring a `Client` / `Server` by hand:

```typescript
import { Client, JsonRpcEnvelope } from "@comline/runtime";

const client = await Client.connect(transport, codec, IR_HASH, new JsonRpcEnvelope());
```

## Format

The generated code exports the package's format:

```typescript
/** The package's wire format (`wire.format`). */
export const Format: Codec = new PackedCodec();
```

It's in a `wire.ts` shared by the package's files when more than one needs it
(`connection.ts` re-exports it), and in the protocol's own file otherwise.

The package's `serve` / `accept` / `connect`, and each lockstep helper, use
it by default; a lockstep helper takes another `Codec` as an optional
argument.

Two codecs ship. Every `Codec` has a `name` (used in the handshake) plus
`encode` / `decode`.

- **`PackedCodec`** (`comline.packed@1`, the default): fixed-width fields with no tags
  or names; see [`comline.packed@1`](../../reference/wire/formats/comline.packed@1.md). A JS value
  doesn't say whether a number is a `u16` or an `f64`, so the generator emits
  a `Layout` for each type (`MessageLayout`, `ChatSendParamsLayout`, ...),
  and every encode and decode in generated code passes it. Calling a codec by
  hand, pass the layout too: `Format.encode(value, MessageLayout)`.
- **`JsonCodec`** (`json@1`).

There's no MessagePack codec for TypeScript yet, so a TypeScript target
can't generate a package whose `wire.format` is `msgpack@1`: `comline package build`
and `comline generation` refuse it.

`u64` and `s64` (and `u128` / `s128`) are `bigint` in both codecs.

## Types-only packages

A package with no protocols, only types, still emits a `Layout` per type. It
imports `Layout` with `import type`, which is erased, so its `package.json`
lists `@comline/runtime` as an optional peer dependency rather than a
dependency. Whoever encodes the types has the runtime already.

## Shipped combinations

Every envelope works with every format the runtime has, except JSON-RPC, which
carries JSON only: a package with a JSON-RPC protocol can't declare another
`wire.format`. What the runtime is proven to speak, feature by feature, is on
the [TypeScript reference page](../../reference/languages/typescript.md#runtime).

A TypeScript peer and a Rust peer interoperate on anything both support: the
handshake, envelopes and codecs are byte-compatible, checked against the same
conformance vectors.
