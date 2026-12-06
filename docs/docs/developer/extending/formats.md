# Formats

A **format** turns values into bytes: a call's parameters, its result and its
error bodies. It decides how a struct, an enum or an integer looks on the
wire. It doesn't decide which call a message is or how a reply says it
failed; that's the [framing](framings.md).

The official formats are `packed@1` (the default), `json@1` and `msgpack@1`.
Their exact bytes are in the [Formats reference](../../reference/wire/formats/index.md).

A format is an [encoding](encodings.md), so it's declared, profiled, proven
and mapped the way every encoding is. This page covers what's particular to a
format.

## Declare and use one

Declare it with `kind = "format"`
([Declare it](encodings.md#1-declare-it)). A package then picks it for its
whole wire in `config.idp`:

```idp title="config.idp"
wire = { format = "com.acme.codec@1" }
```

A format serializes the data the generated code already produces. A format
that needs more from the schema, such as field tags, isn't a plug-in: it needs
a language feature.

## Its profile

A format's profile states every one of these facts. They describe what a
reader does with bytes another version of the schema wrote, which is what the
version comparison reads:

| Fact | Values | Says |
| --- | --- | --- |
| `struct_fields` | `by_position`, `by_name` | whether a struct's fields are told apart by their order or by their names |
| `unknown_field` | `rejected`, `ignored` | what a reader does with a field its schema doesn't have |
| `missing_optional` | `rejected`, `absent` | what a reader does when an optional field isn't there |
| `enum_variants` | `by_name`, `by_index` | whether an enum's variants are told apart by name or by position |
| `unknown_variant` | `rejected`, `tolerated` | what a reader does with a variant its schema doesn't have |
| `integer_width` | `by_value`, `exact` | whether an integer written wider than the reader's type is read when its value fits, or refused |

See [Write the profile](encodings.md#2-write-the-profile) for the file itself.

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
JSON, can ignore it; a positional one, like `packed@1`, needs it. A `Shape`
says only where a value holds integers too wide for `number`.

Generated code builds the class with `new`, imported from the mapping's
`package` ([Map it to a type](encodings.md#5-map-it-to-a-type)).

## Becoming official

A format becomes official the way every encoding does
([Becoming official](encodings.md#becoming-official)).
