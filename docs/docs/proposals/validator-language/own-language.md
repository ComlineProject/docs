# Proposal C — our own language, specified

Status: **draft** · See the [section overview](index.md) for the question
all three answer

**The idea:** keep `validate { assert(…) }` and grow it, but only after it
has a full specification: grammar, types, the exact meaning of each operator,
and conformance vectors. Every addition goes through that spec first.

## Shape

What it would grow to cover what std and users have asked for:

```ids
validator Handle for string {
    min: u32 = 2

    validate {
        assert(value.length >= params.min,
               f"{value.name} must be at least {params.min} characters")
        assert(value matches "[a-z0-9_]+",
               f"{value.name} may only use a-z, 0-9 and _")
    }
}

validator Ordered for Interval {
    validate {
        assert(value.end >= value.start, "end must not be before start")
    }
}

validator AllPositive for s32[] {
    validate {
        assert(all item in value: item > 0, f"{value.name} must all be positive")
    }
}
```

## What has to be specified

Most of this is already decided for Rust; it needs writing down so every
generator does the same:

| Area | Decision needed |
|---|---|
| Numbers | arbitrary precision, or a fixed width every language can reach (Rust uses `i128`; JavaScript needs `BigInt` for it) |
| Overflow | none possible if precision is arbitrary; otherwise the check fails |
| Strings | `length` in Unicode scalar values; comparison by scalar value; no normalisation |
| `matches` | which regex dialect ([I-Regexp](https://www.rfc-editor.org/rfc/rfc9485) is the natural choice) |
| Logic | precedence of `and` / `or` (none today), parentheses, `not` |
| Quantifiers | `all` / `any` over an array only, so they stay bounded by its length |
| Fields | reading a struct's fields when the validator is `for` a struct |
| Totality | every expression evaluates in time bounded by the size of the value |

## What it buys

- **Native code, no interpreter.** Each generator lowers the language to its
  own code, as Rust does today.
- **Full control.** The language grows exactly as far as Comline needs, in
  Comline's syntax, with Comline's diagnostics.
- **Readable by tools as a tree,** since the IR already freezes conditions
  structurally. In principle compatibility could compare simple conditions:
  linear comparisons on integers can be decided.

## What it costs

- **We write and maintain a language.** Every operator needs a spec entry,
  conformance vectors and a lowering in every generator. It's the same work as
  a CEL compiler per language, for a language nobody else uses.
- **Growth pressure doesn't stop.** Each new need ("now string `startsWith`")
  is a language change. The [design record's](../../design/validators.md#constraint-stays-non-turing-complete)
  totality rule bounds it, but doesn't say where to stop.
- **Compatibility stays mostly blind.** Comparing conditions in general is
  undecidable once regex and quantifiers are in. Without a comparer for each
  form, any change counts as narrowing, as today.
- **No in-decoder checking** in general, except for conditions a generator
  recognises as a known pattern, which amounts to rediscovering
  [Proposal A's](closed-set.md) catalog from inside expressions.

## Open

- **Arbitrary precision or a fixed width** for numbers.
- **Whether to recognise common shapes** (`value.length >= params.min` as
  "a minimum length") so tools can treat them as data, or not try.
