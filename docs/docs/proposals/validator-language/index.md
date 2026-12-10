# What a validator can say

Status: **draft** · Raised while planning the standard library: the checks
it needs (an IP address written as text, a valid calendar date) can't be
written in today's `validate` block · Bounded by the
[non-Turing-complete constraint](../../design/validators.md#constraint-stays-non-turing-complete)

**The question:** a `validator` body is a small language of its own, and every
request (a regex, a check that compares two fields, arithmetic) asks it to
grow. **Should it keep growing, be replaced by a language that already
exists, or be replaced by a fixed set of checks?**

Where things stand:

- **The language:** `assert(condition, message)`. A condition compares
  `value`, `value.length`, `params.*` and literals with `== != >= <= > <`,
  joined by `and` / `or` with no precedence. Messages are f-strings
  ([guide](../../guides/idl/validator.md#validate)).
- **It already can't say what std needs:**
  - whether a string is an IPv4 address, an email or an RFC 3339 date: there
    is no way to look inside a string;
  - whether February 30th is a date: a check can't relate one field to
    another;
  - anything about each item of a list, other than through an alias.
- **Every operator costs every generator.**
  - Rust widens every integer and length to `i128` so nothing overflows, and
    counts `length` in Unicode scalar values.
  - TypeScript doesn't run validators yet
    ([core#96](https://github.com/ComlineProject/core/issues/96), step 4d).
    When it does, `"😀".length` is 2 in JavaScript and 1 in Comline, so it
    has to count by code point.
  - Each new operator brings the same questions again (overflow, Unicode,
    totality, panic safety), once per language.
- **Compatibility can't see inside a validator.** Any change to a field's
  effective validators, other than removing them, counts as tightening,
  because "telling a genuine tightening from a loosening in general would mean
  comparing conditions"
  ([schema compatibility](../schema-compatibility.md#constants-aliases-and-validators)).
  Lowering `MinChars(min = 3)` to `min = 2` is reported as major.
- **Validators don't reach the handshake.** The shape hash leaves them out on
  purpose: two peers whose checks differ connect without either noticing.
- **The design record already sets one limit:** whatever the language grows,
  it stays total, with no recursion and no unbounded iteration.

## The first decision: what a validator is for

The proposals below answer differently depending on what a validator
*promises*. That is decided first, on its own page:
**[What a validator is for](purpose.md)**. In short:

- **A contract:** a receiver can rely on a value having passed, whichever
  language the sender was written in. The check must then mean exactly the
  same thing everywhere.
- **A local convenience:** a check each side runs for itself, and
  documentation of intent. Small differences between languages are tolerable.

The page leans towards **a contract**. Most of what follows assumes it.

## The proposals

Three proposals answer the question, written to the same shape. A fourth
page, **native validators**, is an escape hatch that combines with any of
them.

| | Shape | In one line |
|---|---|---|
| [Proposal A](closed-set.md) | `@validators = [MinChars(min = 3), Pattern(regex = "…")]` | a fixed set of checks with meaning defined by the spec; no `validate` bodies |
| [Proposal B](cel.md) | `validate { size(value) >= params.min }` | the bodies are written in CEL, the Common Expression Language |
| [Proposal C](own-language.md) | `validate { assert(value matches "…", …) }` | keep our own language, specify it fully and grow it carefully |
| [Native validators](native.md) | `validator Luhn for string native` | a named check whose code each language supplies; with any of A–C |

## How they compare

| | A fixed set | B CEL | C own language |
|---|---|---|---|
| Who defines what a check means | the Comline spec, one entry per check | the CEL spec | the Comline spec, one entry per operator |
| Custom logic in a schema | none; [native](native.md) for the rest | any total expression | what the language grows to |
| Compatibility can tell widening from narrowing | **yes,** per check (`min` 3 → 2 widens) | no | only for what a comparer is written for |
| New capability means | a new check, in every generator | nothing; CEL has it or doesn't | a new operator, in every generator |
| How it runs | generated native code | a CEL interpreter in each runtime, or a CEL compiler per generator | generated native code |
| Can be checked inside the decoder ([benchmarks](../validator-benchmarks.md)) | yes, each check is known | no | in principle, per operator |
| Docs, editor and fuzzers can read it | yes, they're data | as text | as a tree |
| Total by construction | yes | yes | only if we keep it so |
| Already used by | Smithy constraint traits, JSON Schema, OpenAPI, protovalidate's standard rules | Kubernetes, protovalidate's custom rules, Google APIs | — |

## Leaning

**[Proposal A](closed-set.md) plus [native validators](native.md), with
[B](cel.md) kept in reserve.**

- A fixed set covers almost everything std and typical schemas need: lengths,
  ranges, one of a list of values, a regex, and well-known text formats.
- Its checks are data, not code, so compatibility, docs, the editor, the
  fuzzers and the decoder can all reason about them. No other proposal gives
  that.
- What it can't say goes to native validators. Their code differs per
  language, so they are marked as such.
- If schemas keep needing logic that neither covers, CEL can be added later as
  one more check, `Expr(cel = "…")`, without undoing A.

## Shared by all three

- **Totality:** every check ends, and a failing check never crashes. A check
  that can't be evaluated (an index past the end, an overflow) fails; it
  never panics.
- **`length` counts Unicode scalar values** for strings and elements for
  arrays, in every language.
- **`@validators` stays where it is,** on fields and on `type` aliases, and
  [`validate_on_decode`](../../reference/package/user-configuration.md#validate_on_decode)
  keeps deciding when checks run.
- **The frozen form changes,** so whichever is chosen lands as a step of an
  [IR format migration](../ir-migrations/index.md).
- **No transition period.** Comline is pre-1.0. Today's `validate { assert }`
  bodies change or go in one step, along with the std validators that use
  them.

## Open, whichever is chosen

- **[What a validator is for](purpose.md),** and with it whether a
  validator set travels in the handshake.
- **Messages:** with A there is no `assert` to carry a message. Does each
  check have a fixed message, can `@validators` override it, or both?
- **Checks that relate fields** ("end after start", "Feb 30th"): a few
  built-in checks, native validators, or only for std types whose meaning std
  defines.
- **Where the std types' own checks live** (`Timestamp.nanos < 1e9`, a valid
  `Date`): as ordinary `@validators` in std's schemas, or as checks std's
  types carry intrinsically.
