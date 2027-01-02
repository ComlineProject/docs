# Formats

A **format** turns values into bytes: a call's parameters, its result and its
error bodies. It decides how a struct, an enum or an integer looks on the
wire. It doesn't decide which call a message is or how a reply says it
failed; that's the [envelope](envelopes.md).

The official formats are `comline.packed@1` (the default), `json@1` and `msgpack@1`.
Their exact bytes are in the [Formats reference](../../reference/wire/formats/index.md).

A format is a [wire entry](wire.md), so it's declared, profiled, proven
and mapped the way every wire entry is. This page covers what's particular to a
format.

## Declare and use one

Declare it with `kind = "format"`
([Declare it](wire.md#1-declare-it)). A package then picks it for its
whole wire in `config.idp`:

```idp title="config.idp"
wire = { format = "com.acme.codec@1" }
```

A format serializes the data the generated code already produces. A format
that needs more from the schema, such as field tags, isn't a plug-in: it needs
a language feature.

## Its profile

A format's profile states every one of these facts. Most describe what a
reader does with bytes another version of the schema wrote, which is what the
version comparison reads:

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

`output` decides which envelopes the format fits. An envelope whose `payload` is
`json`, such as `jsonrpc@1`, writes the format's output into its own JSON. A
protocol on one encodes with the package's format if that format's `output` is
`json`, and with `json@1` if it isn't.

See [Write the profile](wire.md#2-write-the-profile) for the file itself.

## Its vectors

A format is proven with `encode` and `decode` cases
([Ops](../../reference/conformance/wire.md#ops)):

- an **`encode`** case gives a `format`, a `value` and, where its bounds
  matter, a `type`, and the exact bytes it must encode to. A value over its
  type's bounds must be refused;
- a **`decode`** case gives bytes written by a *different* type from the one
  it reads into: a field more or fewer, another order, an extra variant, a
  wider integer. The result shows each profile fact at work.

## Implementing it

### In Rust

Implement `WireFormat` from `comline-runtime`:

```rust
pub trait WireFormat {
    fn name(&self) -> &'static str;

    fn encode<T: Serialize + ?Sized>(&self, value: &T, out: &mut dyn BufMut)
        -> Result<(), RuntimeError>;

    fn decode<'de, T: Deserialize<'de>>(&self, bytes: &'de [u8])
        -> Result<T, RuntimeError>;

    // Provided: the exact length `encode` writes, by running it into a counter.
    fn encoded_len<T: Serialize + ?Sized>(&self, value: &T) -> Result<usize, RuntimeError>;
}
```

- **`name`** is the versioned name, `com.acme.codec@1`. It's folded into the
  handshake, so two ends speaking different formats are caught.
- **`encode`** appends to a buffer the caller owns. It never returns a `Vec`.
- **`decode`** may borrow from `bytes`, so decoded strings can point straight
  into the receive buffer.
- Generated code is plain `serde`, so a format is a `serde` serializer and
  deserializer.

Generated code builds the type with `Type::default()`.

### In TypeScript

Implement `Codec` from `@comline/runtime`:

```ts
interface Codec {
  readonly name: string;
  encode(value: unknown, layout?: Layout): Uint8Array;
  decode<T>(bytes: Uint8Array, shape?: Shape | Layout): T;
}
```

Generated code passes each type's `Layout`. A self-describing format, like
JSON, can ignore it; a positional one, like `comline.packed@1`, needs it. A `Shape`
says only where a value holds integers too wide for `number`.

Generated code builds the class with `new`, imported from the mapping's
`package` ([Map it to a type](wire.md#5-map-it-to-a-type)).

## Becoming official

A format becomes official the way every wire entry does
([Becoming official](wire.md#becoming-official)).
