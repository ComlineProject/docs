# A format described by its rules

Status: **under discussion** · part of [Shared runtime core](index.md) · for
[stage 3](generated-codecs.md) · tracked in
[generation#250](https://github.com/ComlineProject/generation/issues/250)

**The question:** a custom format needs a codec written by hand in every
language: a `WireFormat` in Rust, a `Codec` in TypeScript, and one more for each
language after that. How is it written once, with no loss of speed?

**The answer proposed here:** the package describes the format's bytes as data,
by choosing from a fixed list of rules. Each generator already turns types into
code, and it uses the description for the bytes. A format that the rules can
describe needs no code in any language.

## What it looks like

A profile gets a `rules` section. This is a complete format: big-endian, with
16-bit lengths.

```json title="profiles/ledger.json"
{
  "name": "com.acme.ledger@1",
  "kind": "format",
  "rules": {
    "integers": "fixed_be",
    "floats": "fixed_be",
    "bool": { "false": "00", "true": "01" },
    "unit": "",
    "char": "utf8",
    "string": "fixed_16_be",
    "array": "fixed_16_be",
    "fixed_array": "none",
    "option": { "absent": "00", "present": "01" },
    "struct": { "fields": "by_position", "header": "none" },
    "enum": { "variants": "by_index", "tag": "fixed_8" }
  }
}
```

There are three kinds of answer in it:

- **A primitive, by name:** how a number is written (`fixed_be`,
  `varint_leb128`, `msgpack_int`), or the length in front of a string or an array.
- **Literal bytes, in hex,** for what never varies: `true`, `()`, the mark of an
  absent option.
- **A choice of structure:** fields by position or by name, variants by index or
  by name.

Integers can differ by width or sign where a format needs it:
`{ "u8": "fixed_le", "s8": "fixed_le", "unsigned": "varint_leb128", "signed": "varint_zigzag" }`.

## Why this shape

**A new primitive costs a generator nothing.** The rule's name is the name of a
function in the language's runtime. Where `comline.packed@1` renders
`w.varint(n)`, another format renders `w.u16be(n)`. A primitive is one function
to write and one to read, per language, and every format can then use it. Only the
structure choices reach the code that renders types, and there are few of them.

**Part of it exists.** The specification's catalog already describes how many
bytes each official format takes, as data (`sizes`), and core computes a type's
size from it without knowing which format it is. `rules` goes one step further,
from how many bytes to which ones.

## Does it hold up?

A throwaway prototype says yes for binary formats. It is one interpreter of
about 235 lines, with no format's name in it, driven only by a description:

| Format | Checked against | Result |
|---|---|---|
| `comline.packed@1` | its 110 official vectors, encoding and decoding | all pass |
| `msgpack@1` | its 98 official vectors, encoding and decoding | all pass |
| postcard | the crate's bytes for a struct with 19 fields of every kind | same bytes, and read back |
| borsh | the same | same bytes, and read back |
| bincode 1 | the same | same bytes, and read back |
| CBOR, fields by name | the bytes `ciborium` writes for it | same bytes; reading not tried |

**Not tried:** `json@1`, reading fields by name, unions, and speed.

**What the rules don't cover:**

| Format | Why |
|---|---|
| Protobuf | needs a number on every field, which a schema doesn't have. That's a [language feature](../extensibility.md#what-a-format-cant-be), not a format's rule |
| Cap'n Proto, FlatBuffers | values point to each other by offset instead of following one another |
| Bit-packed or delta-encoded values | a value's bytes depend on the values before it |
| XDR | pads to 4 bytes. One more rule would cover it, if someone needs it |

These keep what exists today: a type per language, named in `map`.

## Proposed decisions

### 1. A closed list of rules, and not a language for describing bytes

The catalog lists the rules, as it lists facts. A build refuses a name that isn't
listed. A small language would cover more formats, but every generator would have
to compile it, and core couldn't work out sizes or facts from it.

**The cost:** a package can't add a primitive by itself. It proposes one to the
specification, with vectors, and uses `map` until it's there.

### 2. The first version covers what the prototype checked

- **First:** little and big-endian numbers, LEB128 and zigzag varints,
  MessagePack's tokens, and lengths of 8 to 64 bits. That covers packed,
  MessagePack, postcard, borsh and bincode.
- **Then:** fields by name, with CBOR's tokens. Skipping an unknown field needs
  bytes that say how long they are, so a build refuses `ignored` on a format
  whose primitives don't.
- **Last:** JSON. It's text, with whitespace and escapes, so it needs its own
  tokens.
- **Not yet:** unions. No official format has vectors for one.

### 3. In the profile for a custom format, in the catalog for an official one

- **A custom format's rules are in its profile,** so the profile's hash already
  covers them. Changing the bytes under the same name shows as a change.
- **An official format's rules go beside its `sizes`** in the catalog, so the
  official profiles, and every hash that depends on them, stay as they are.
- **Official and custom formats use the same rules.** Nothing is possible only
  for an official one.
- Generators read the frozen package, so the rules are frozen with the
  declaration. It would be an optional field, left out where there are none.

### 4. The facts and the sizes follow from the rules

A profile with `rules` doesn't state facts: core works them out, so the two can't
disagree.

| Fact | Follows from |
|---|---|
| `struct_fields`, `enum_variants` | the same choice in the rules |
| `unknown_field`, `missing_optional` | `rejected` by position; by name, the rules say which |
| `unknown_variant` | `rejected` |
| `integer_width` | `by_value` if every width is written by one primitive that writes only the value, such as `msgpack_int`. Otherwise `exact`, the strict reading |
| `output` | `json` for JSON's tokens, otherwise `bytes` |

For `comline.packed@1` and `msgpack@1` this gives the facts their profiles state.
Sizes follow too, so generated docs can show how many bytes a type takes in a
custom format, which today they do only for an official one.

### 5. A build runs the vectors

An interpreter of the rules in core can encode and decode every case while the
package builds. So for a described format:

- **a build refuses a description that doesn't match its vectors,** with no
  implementation to run and no `comline conformance` step;
- **`inspect` needs no caveat.** Today it says that no run of an implementation is
  recorded. Here the build is the run.

The author still writes a few vectors, ideally captured from the system the
format comes from. They show that the description is the format that was meant.
That a language renders the rules correctly is proven once, in that language's CI,
by the vectors each primitive has.

### 6. Reading is always strict

Every primitive accepts one spelling of a value and refuses the rest, as
`comline.packed@1` does: a varint in its shortest form, a length no larger than
the bytes left. A description can't loosen it. A format that must accept several
spellings, as MessagePack does for integers, has a primitive that says so.

A value whose length doesn't fit its header (more than 65,535 bytes for
`fixed_16_be`) is refused when writing.

A build also refuses rules that can't be read back, such as an absent option whose
bytes could start a present one.

### 7. A generator that can't render a rule refuses

It names the rule and the language, when generating. It doesn't fall back to
something else. If the package or the consumer has a `map` for that language, the
mapped type is used instead, as today.

### 8. Compression and encryption aren't rules

They work on finished bytes and never see a type. Like an envelope, they can be
written once in the [shared core](core-interface.md). They'd be their own kind of
wire entry, with their own proposal.

## What each language does

**Rust** keeps its `serde` derives. The runtime gets one `serde` format that takes
the rules as constants of a type, and the generator writes that type:

```rust
/// `com.acme.ledger@1`
pub struct Ledger;
impl Rules for Ledger {
    type Int = FixedBe;
    type Float = FixedBe;
    type StrLen = Fixed16Be;
    // ...
}
// used as `Described<Ledger>`
```

The rules are known when it compiles, so nothing is looked up for each value.
`Packed` stays as it is, and is the independent check that the described
`comline.packed@1` writes the same bytes.

**TypeScript** has `PackedCodec`, which already walks each type's `Layout`. A
described format is the same walk with other primitives. When stage 3 renders a
function per type, the rules choose the calls in it.

**A new language** writes the primitives and the structure choices once. Every
format described with them then works, official or not.

## Alternatives

| | Why not |
|---|---|
| Share one codec through the C ABI or wasm | every field of every value is converted at the boundary, on every call |
| A language for describing bytes | see [decision 1](#1-a-closed-list-of-rules-and-not-a-language-for-describing-bytes) |
| Build stage 3 for the three official formats, and open it later | the plan and every generator that reads it would change a second time |
| Keep a codec per language | the cost this is meant to remove |

## Order of work

1. **The rules in the catalog,** with a description of `comline.packed@1` and
   `msgpack@1`, and the interpreter in core that runs their vectors.
2. **A package can state `rules`:** facts and sizes follow, and a build runs the
   vectors.
3. **Rust and TypeScript use them,** Rust through `Described` and TypeScript through
   the walk it has. A custom format then works in both with no code, before stage 3.
4. **Stage 3's plan reads the same rules** and renders faster code from them.
   Nothing a package wrote changes.

Each step is held to the [benchmark gates](verification.md). `Packed` and
`PackedCodec` stay until a replacement is as fast.

## To discuss

- **Is a closed list right?** It's what keeps the cost per language low. It also
  means that a format with one unusual rule waits for the specification, or
  writes a codec per language.
- **Should custom formats come before stage 3?** Step 3 delivers them sooner, on
  TypeScript's slower walk. Going straight to stage 3 skips that work, and custom
  formats wait for it.
- **Should fields by name be in the first version?** They're the most likely
  request after packed ones, and reading them is the largest part not yet tried.
- **May a profile with `rules` still state facts?** Refusing them is simplest.
  Allowing them, if they agree, would let one profile serve an older core.
