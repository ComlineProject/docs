# Official wire profiles

The formats, envelopes and handshakes every package can name without
declaring them: `comline.packed@1`, `comline.call@2`, `comline.handshake@1` and the rest. They're
declared by the official wire package, which is built into the
toolchain the way `std` is. Each declaration comes with a **profile**: the
facts its encoding states about how it encodes, each proven by the
conformance vectors in the specification's corpus. A package can declare its own
the same way ([Wire](../../developer/extending/wire.md)).

The tables below are generated from those profiles, as core embeds them. What
each fact and value means is in [Facts](../facts/index.md#wire-profile-facts).

## The profiles

<!-- wire:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

### Formats

| format | `struct_fields` | `unknown_field` | `missing_optional` | `enum_variants` | `unknown_variant` | `integer_width` | `output` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `comline.packed@1` | `by_position` | `rejected` | `rejected` | `by_index` | `rejected` | `exact` | `bytes` |
| `json@1` | `by_name` | `ignored` | `absent` | `by_name` | `rejected` | `by_value` | `json` |
| `msgpack@1` | `by_position` | `rejected` | `rejected` | `by_name` | `rejected` | `by_value` | `bytes` |

### Envelopes

| envelope | `calls` | `directions` | `errors` | `payload` | `protocol` |
| --- | --- | --- | --- | --- | --- |
| `jsonrpc@1` | `by_name` | `both` | `by_ordinal` | `json` | `unnamed` |
| `comline.call@1` | `by_index` | `one` | `by_ordinal` | `opaque` | `unnamed` |
| `comline.call@2` | `by_index` | `both` | `by_ordinal` | `opaque` | `named` |
| `comline.call@3` | `by_id` | `both` | `by_ordinal` | `opaque` | `named` |

### Handshakes

| handshake | `schema_agreement` | `wire_agreement` | `schema_comparison` |
| --- | --- | --- | --- |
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

The version comparison reads a profile's facts too, to decide
[how big a change is](../versioning.md#rules-that-depend-on-the-wire).
