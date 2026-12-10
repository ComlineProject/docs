# Proposal A — a fixed set of checks

Status: **draft, leaning** · See the [section overview](index.md) for the
question all three answer

**The idea:** the spec defines a fixed catalog of checks, each with an exact
meaning and conformance vectors. A schema picks from the catalog and binds
its parameters. There are no `validate` bodies. A `validator` declaration
becomes a named bundle of catalog checks.

## Shape

Using a check looks as it does today:

```ids
use std::validators::{MinChars, Pattern, IntRange}

struct Account {
    @validators = [MinChars(min = 2), Pattern(regex = "[a-z0-9_]+")]
    handle: char[max 32]

    @validators = [IntRange(min = 1, max = 12)]
    month: u8
}
```

A user's own validator is a bundle, with parameters passed through:

```ids
/// A handle: 2 or more lowercase letters, digits or underscores.
validator Handle for string = [MinChars(min = 2), Pattern(regex = "[a-z0-9_]+")]

/// A port a service may listen on.
/// @lowest: the lowest port allowed
validator Port for u16 {
    lowest: u16 = 1
} = [IntRange(min = params.lowest)]
```

The catalog checks are declared in std as `intrinsic`: a declaration with
targets and parameters, and no body. Its meaning is in the spec:

```ids
/// Checks a string has at least `min` characters.
/// @min: the fewest characters allowed
validator MinChars for string intrinsic {
    min: u32
}
```

## The catalog

A starting point. Each entry gets a spec section, a fixed message, and
vectors that must pass and must fail.

| Check | For | Meaning |
|---|---|---|
| `NonEmpty` | `string`, `any[]` | length > 0 |
| `MinChars(min)` | `string` | at least `min` Unicode scalar values |
| `MinItems(min)` | `any[]` | at least `min` elements |
| `IntRange(min, max)` | integers | `min ≤ value ≤ max`, compared exactly, without overflow |
| `FloatRange(min, max, min_exclusive, max_exclusive)` | `f32`, `f64` | the range; NaN always fails |
| `OneOf(values)` | integers, `string` | the value is one of a list of literals |
| `Pattern(regex)` | `string` | the whole string matches an [I-Regexp](https://www.rfc-editor.org/rfc/rfc9485) (RFC 9485) |
| `UniqueItems` | `any[]` | no two elements are equal |
| `Format(…)` or one check each | `string` | a well-known text form: `email`, `uri`, `hostname`, `ipv4`, `ipv6`, `uuid`, `date`, `date-time` (RFC 3339) |

**Why I-Regexp:** it's a subset of regex defined by the IETF precisely so the
same pattern means the same thing across engines. It has no backreferences
or lookaround, so it runs in linear time. Rust's `regex` crate, JavaScript's
`RegExp` with the `u` flag, and most other engines run it unchanged or after a
mechanical rewrite.

**Formats** are where a fixed set does better than any expression language.
"Is this an email?" has no good regex. Each format here gets one definition,
citing its RFC, and the same vectors in every language.

## Retirement of today's language

- `validate { assert(…) }` goes. Its conditions can all be written with
  catalog checks: `value.length >= params.min` is `MinChars` or `MinItems`;
  comparisons are `IntRange`.
- std's `StringBounds` goes. A maximum belongs in the type and a minimum is
  `MinChars`, which was already the guidance.
- The condition tree in the IR (`Condition`, `Comparison`, `Operand`) is
  replaced by a check's name and its bound arguments.

## What this buys

- **Compatibility can compare checks.** Each check knows when it widens:
  `MinChars` 3 → 2 widens, `IntRange` 1..12 → 1..31 widens, `OneOf` gaining a
  value widens. Compatibility can then report a minor change instead of a
  blanket "validation tightened". `Pattern` stays opaque: any change to it
  counts as narrowing.
- **The decoder can run them.** A known check can be lowered into the decoder,
  checked as the value is read, instead of in a second pass. This is the
  in-decoder check that [validator benchmarks](../validator-benchmarks.md)
  wants to measure.
- **Tools read them as data:**
  - the [doc model](../auto-documentation/index.md) can render "2–32
    characters, lowercase letters, digits and `_`";
  - the editor can explain a check on hover;
  - fuzzers and conformance can generate values that pass and values that
    fail.
- **A fixed cost per generator.** A generator implements a known list, and
  `features.json` can say which checks it supports.

## What it costs

- **No logic in schemas.** Whatever the catalog can't say needs a
  [native validator](native.md), whose code is outside the schema.
- **Every new check is a toolchain release** that every generator has to
  catch up with.
- **A regex engine in every runtime** that runs `Pattern`. Most languages ship
  one. Rust's `regex` crate is a dependency, though only for packages that use
  `Pattern`.
- **The catalog's edges are a judgement call.** "Is `UniqueItems` in or out?"
  is decided per check, each time.

## Open

- **Bundles with parameters** (`Port` above): worth having, or does a bundle
  take fixed arguments only?
- **Formats:** one `Format(name)` check, or one check per format (`Email`,
  `Uri`, …) that can be imported and documented one by one.
- **Messages:** a fixed message per check, an override in `@validators`
  (`MinChars(min = 2, message = "…")`), or both.
- **A check that relates fields** (`end` after `start`): a few built-in ones,
  or always [native](native.md).
