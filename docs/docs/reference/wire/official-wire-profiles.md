# Official wire profiles

The formats, envelopes and handshakes every package can name without
declaring them: `comline.packed@1`, `comline.call@2`, `comline.handshake@1` and the rest. They're
declared by the official wire package, which is built into the
toolchain the way `std` is. Each declaration comes with a **profile**: the
facts its encoding states about how it encodes, each proven by the
conformance vectors in the specification's corpus. A package can declare its own
the same way ([Wire](../../developer/extending/wire.md)).

The tables below are generated from those profiles, as core embeds them, and
from the specification's catalog of facts.

## What the facts mean

### Of a format

<!-- format-facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Values |
|---|---|---|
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
|---|---|---|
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
|---|---|---|
| `schema_agreement` | Whether the handshake checks both ends were built from compatible schemas. | `true`: it does, and refuses a peer that wasn't<br>`false`: it doesn't |
| `wire_agreement` | Whether the handshake checks both ends use the same format and envelope. | `true`: it does, and refuses a peer that doesn't<br>`false`: it doesn't |
| `schema_comparison` | What the handshake compares to judge two ends' schemas, which decides whether a change in one protocol can refuse the others: sets of protocols on their own connections need `per_protocol`. A profile that doesn't state it is `whole_schema`, the safe reading: such a handshake can't carry sets. | `per_protocol`: each protocol on its own, by its line and shape, so a protocol that differs is refused and the rest connect<br>`whole_schema`: the whole package at once, by one fingerprint, so any change refuses every protocol |

<!-- handshake-facts:end -->

## The profiles

<!-- wire:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

### Formats

| format | `struct_fields` | `unknown_field` | `missing_optional` | `enum_variants` | `unknown_variant` | `integer_width` | `output` |
|---|---|---|---|---|---|---|---|
| `comline.packed@1` | `by_position` | `rejected` | `rejected` | `by_index` | `rejected` | `exact` | `bytes` |
| `json@1` | `by_name` | `ignored` | `absent` | `by_name` | `rejected` | `by_value` | `json` |
| `msgpack@1` | `by_position` | `rejected` | `rejected` | `by_name` | `rejected` | `by_value` | `bytes` |

### Envelopes

| envelope | `calls` | `directions` | `errors` | `payload` | `protocol` |
|---|---|---|---|---|---|
| `jsonrpc@1` | `by_name` | `both` | `by_ordinal` | `json` | `unnamed` |
| `comline.call@1` | `by_index` | `one` | `by_ordinal` | `opaque` | `unnamed` |
| `comline.call@2` | `by_index` | `both` | `by_ordinal` | `opaque` | `named` |
| `comline.call@3` | `by_id` | `both` | `by_ordinal` | `opaque` | `named` |

### Handshakes

| handshake | `schema_agreement` | `wire_agreement` | `schema_comparison` |
|---|---|---|---|
| `comline.handshake@1` | true | true | `whole_schema` |
| `comline.handshake@2` | true | true | `per_protocol` |

<!-- wire:end -->

## `char` and bounds

Each format's choices for a single `char`, and for values with a bound
(`char[max N]`, `T[max N]`, `@max_depth`, [core#98](https://github.com/ComlineProject/core/issues/98)).
Bounds don't change the bytes, only what a decoder accepts. A value over its
bound is refused while decoding, like malformed input, and an encoder refuses
to write it.

| Format | One `char` | `T[max N]` | `char[max N]` |
| --- | --- | --- | --- |
| [`comline.packed@1`](formats/comline.packed@1.md#char) | its UTF-8 bytes, 1 to 4, no prefix, checked by the strict UTF-8 check | a count prefix above N refused before allocating | a byte length above 4 × N refused before reading; then counted exactly during the UTF-8 check |
| `msgpack@1` | a one-character string (`fixstr`, 2 to 5 bytes) | a count prefix above N refused before allocating | a byte length above 4 × N refused; then counted exactly |
| `json@1` | a one-character string, `"a"` | refused at item N + 1, which isn't built | counted after unescaping; the frame limit caps the allocation |

- **Characters, not bytes.** A string's maximum counts Unicode scalar values,
  and text is never normalized: what's sent is what's counted.
- **Depth:** a type that can contain itself, under `@max_depth = D`, is
  refused at level D + 1 (the outermost value is level 1), in every format.
- **Proven** by each format's vectors in the
  [specification's corpus](https://github.com/ComlineProject/specification/tree/main/vectors):
  - a single `char` of 1 to 4 bytes, and bytes that aren't one character;
  - each bound at its maximum and one over;
  - multi-byte characters near the limit, both under by characters and over by bytes, and the reverse;
  - the depth limit, on decode and encode.
- **No profile fact** covers bounds: every format checks them the same way.
  A changed maximum is a breaking change in the version comparison. It also
  changes the protocol's wire-shape hash in the `comline.handshake@2` compatibility
  facts.

## The guarantees they keep

A protocol keeps a [guarantee](../../guides/idl/protocol.md#giving-up-a-guarantee)
when what it uses establishes it:

- **Schema agreement** and **wire agreement** come from the handshake,
  where its profile states them `true`. `none` isn't declared, because it's the
  absence of a handshake, so it establishes neither.
- **Wire conformance** holds when the format and envelope ship conformance
  vectors. Every official one does.
- **Version honesty** is held until releases can lower a bump.

`comline inspect` shows which of these each protocol keeps, and why
([comline inspect](../tools/cli/inspect.md)).

A profile's facts are also what the version comparison will turn into bumps.
That comparison, and a protocol's compatibility facts (its line, version and
shape hash), aren't built yet
([core#119](https://github.com/ComlineProject/core/issues/119)).
