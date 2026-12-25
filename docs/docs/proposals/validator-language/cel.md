# Proposal B — CEL

Status: **draft** · See the [section overview](index.md) for the question
all three answer

**The idea:** `validate` bodies are written in
[CEL](https://cel.dev), the Common Expression Language, instead of our own
language. CEL is designed for exactly this job: short, side-effect-free
checks that always terminate. It already has a spec, a conformance suite and
implementations in several languages.

## Shape

```ids
/// A string of at least `min` characters, lowercase letters, digits and `_`.
/// @min: the fewest characters allowed
validator Handle for string {
    min: u32 = 2

    validate {
        size(value) >= params.min : f"{value.name} must be at least {params.min} characters"
        value.matches('^[a-z0-9_]+$') : f"{value.name} may only use a-z, 0-9 and _"
    }
}

/// An interval whose end isn't before its start.
validator Ordered for Interval {
    validate {
        value.end >= value.start : "end must not be before start"
    }
}
```

Each line is a CEL expression that must be `true`, with a message. The
second example checks a whole struct, which today's language can't do.

## What CEL brings

- **It's total by design.** No loops beyond bounded macros (`all`, `exists`,
  `map` over a list), no recursion, no side effects. Kubernetes estimates
  each expression's cost before running it and refuses one that's too
  expensive.
- **It has the operators people keep asking for:** arithmetic, string
  functions (`startsWith`, `contains`, `matches`), list quantifiers
  (`value.all(x, x > 0)`), timestamps and durations, and field access across
  a struct.
- **Its semantics are already written down.** Integer overflow is an error,
  not a wrap. `size()` of a string counts code points, which matches Comline's
  `length`.
- **It's in use at scale:** Kubernetes CRD and admission validation,
  protovalidate's custom rules, Google's API policies.

## What it costs

- **A runtime dependency in every language.** Either each runtime embeds a
  CEL interpreter, which parses and evaluates the expression at run time, or
  each generator compiles CEL to native code, which means writing a CEL
  compiler per language: the same cost as [Proposal C](own-language.md), for
  a larger language.
- **Uneven implementations.** Google maintains the Go, Java and C++
  implementations. Rust, JavaScript and Python have community ones, of varying
  completeness. A contract (see [what a validator is for](purpose.md)) needs
  each one to pass CEL's conformance suite, which isn't true of all of them
  today.
- **Opaque to tools.** Compatibility can't tell whether a changed expression
  widens or narrows, so any change still counts as narrowing. Docs can show
  the expression's text but not explain it.
- **No in-decoder checking.** An interpreted expression runs after decoding,
  as a second pass.
- **Its own type system to map.** CEL's types (`int` is 64-bit signed,
  `uint` 64-bit unsigned, no 8/16/32-bit types, no `u128`) have to be mapped
  from Comline's, including what happens at the edges.
- **Regex is RE2 syntax,** not I-Regexp. RE2 is linear-time too, but a
  pattern accepted by one engine might not behave the same in another
  language's engine.

## Open

- **Interpreted or compiled:** an interpreter per runtime is less work per
  language but a heavy dependency; compiling means a compiler per language.
- **A subset:** whether to allow all of CEL or only a profile of it (no
  timestamps, no maps, …) that is cheaper to implement and to prove.
- **As one check inside [Proposal A](closed-set.md),** `Expr(cel = "…")`,
  rather than the whole language. This is the "kept in reserve" form the
  [overview](index.md#leaning) leans towards.
