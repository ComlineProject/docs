# Validator checks

Status: **under discussion** · the outline [agreed](#agreed) 2026-12-24,
nothing built · Would change how generated code
[runs validators](../design/validators.md#phase-4-runtime-enforcement-design) ·
Treats a message as the Errors proposal does
([docs#259](https://github.com/ComlineProject/docs/pull/259))

**The question:** what can a validator check, where does its check run, and what
does a failed check report? Today a validator can't compare two fields, some
checks are skipped without a word, and most of what a check costs goes into text
that nobody reads.

## Where things stand

- **A validator checks one value:** a number, some text or a list. It can name a
  struct after `for`, but it can't read the struct's fields. So nothing can say
  that `low` is at most `high`.
- **Some checks never run.** `@validators` on an argument is accepted and then
  dropped ([core#379](https://github.com/ComlineProject/core/issues/379)). An
  alias's validators don't run when a function returns the alias itself
  ([comline-rust#203](https://github.com/ComlineProject/comline-rust/issues/203)).
  TypeScript runs none
  ([core#96](https://github.com/ComlineProject/core/issues/96)).
- **Decoding doesn't list every failure,** even though `"collect"` is the
  default. Each nested struct checks itself while it's decoded, so the first bad
  one ends the decoding. For a team with five bad names, some of them in nested
  structs, it reports one: `first must be at least 2 characters`, without saying
  whose. `validate()` on the same value lists all five, with their places.
- **In a call, nobody reads that text.** The caller gets a fault.
- **The text is most of the cost.** Every field's place is written into a
  `String` before its check, even when the value is valid
  ([comline-rust#202](https://github.com/ComlineProject/comline-rust/issues/202)).
- **A condition can say little.** It has no parentheses, `not`, `true`,
  decimals, constants or enum variants. And `a or b and c` means
  `(a or b) and c`, the opposite of most languages.

## Agreed

On 2026-12-24:

1. **Rules stay in validators.** A struct doesn't get a `validate` block of its
   own. A validator for a struct reads the struct's fields through `value`.
2. **`@validators` on an argument runs,** as it does on a field.
3. **A struct's declaration doesn't take `@validators` for now.** A rule for a
   whole struct goes on an alias of it.
4. **Decoding stops at the first failed check.** `validate()` still lists all of
   them.
5. **A message doesn't name the place.** The place is printed in front of it, and
   `value.name` goes.

The rest of this page is how that could work, with suggestions of its own. What
still needs a decision is under [Open](#open).

## Rules about a whole struct

```ids
struct Range {
    low: u32
    high: u32
}

/// The low end is at most the high end.
validator Ordered for Range {
    validate {
        assert(value.low <= value.high, f"{value.low} is above {value.high}")
    }
}

@validators = [Ordered]
type OrderedRange = Range

struct Booking {
    nights: OrderedRange
}
```

- **`for` says which fields there are.** Reading one that the struct doesn't have
  is a build error at the validator, as `value.length` on a number is today.
- **With several types after `for`, each needs the fields that are read.**
  `validator Ordered for Range, Window` needs a `low` and a `high` in both. That's
  what a trait would ask for, without adding traits to the language.
- **Nothing is matched at run time.** Every place that uses a validator has one
  known type, and the check is generated for that type. std's `NonEmpty` already
  works this way: it counts characters in a text, and compares a length for a
  list.
- **A path can go deeper:** through a struct, as in `value.start.hour`, and to the
  length of a text or a list, as in `value.names.length`. It never goes into a
  list's items.
- **An alias carries the rule wherever it's used:** in fields, list items,
  arguments and returns. Its weakness is that a plain `Range` isn't checked, and
  nothing says so. Allowing `@validators` on the struct's declaration would fix
  that, and adding it later breaks no schema.

## Where checks run

| The value | Today | Proposed |
|---|---|---|
| a field, or an item of a list | checked | checked |
| an argument, through its type's alias | checked | checked |
| an argument, through its own `@validators` | dropped | checked |
| a returned struct | checked | checked |
| a returned alias, or a list of one | not checked | checked |
| a value about to be sent | not checked | checked first, as [bounds on types](type-bounds/max-only.md#senders-by-format-and-envelope) decided |
| any of these in TypeScript | not checked | as in Rust |

```ids
protocol Accounts {
    function deposit(@validators = [IntRange(min = 1)] amount: u32) -> bool;
}
```

Adding a validator to an argument tightens what's accepted, so it's a major
change, as on a field.

## Decoding stops at the first failure

- **Whoever wants the full list already has the value.** A form with several wrong
  fields calls `validate()` before it sends anything, and gets each failure with
  its place.
- **A provider refuses a bad call before any handler runs,** and the caller hears
  the same fault either way. Once senders check too, a caller with the same
  version doesn't get that far.
- **Refusing a value costs about as much as not checking it.** For 10,000 names
  that are all too short, 20 KB of `comline.packed@1` on one x86-64 machine:

    | | Time | Peak memory |
    |---|---|---|
    | without checks | 479 µs | 0.6 MB |
    | `"first"` | 483 µs | 0.6 MB |
    | `"collect"` | 2,595 µs | 2.2 MB |

    When the names are valid, `"first"` and `"collect"` cost the same.

- **`validate_on_decode` only turns checks off.** `"collect"` and `"first"` go. So
  do `--validate-on-decode` and `COMLINE_GENERATE_VALIDATE_ON_DECODE`, which can
  only pick between those two. `{ off = "why" }` stays as it is.
- **It suits [generated codecs](shared-runtime-core/generated-codecs.md),** which
  could check a field as soon as it's read, and skip the rest of the message.

## Messages

```ids
assert(value.length >= params.min, f"must be at least {params.min} characters")
```

```text
people[1].first: must be at least 2 characters
```

- **The place is printed in front of every message.** A failure already carries
  it separately, so a message that names it says it twice.
- **`value.name` goes,** because it would hide a field called `name`. std's
  messages change with it.
- **A message is optional.** Without one, the condition is printed with its values
  filled in: `people[1].first: value.length >= 2`. This is a suggestion, to match
  what the Errors proposal agreed for errors.
- **A message is only for whoever reads the failure.** It's never sent, so
  changing it is a patch
  ([core#380](https://github.com/ComlineProject/core/issues/380)).
- **Its placeholders are checked when building**
  ([core#381](https://github.com/ComlineProject/core/issues/381)).

## What a condition can say

There's still one kind of `assert`. What grows is its condition, and it stays
[total](../design/validators.md#constraint-stays-non-turing-complete): no loops
and no recursion.

| | Today | Proposed |
|---|---|---|
| `a or b and c` | means `(a or b) and c` | a build error that asks for parentheses |
| parentheses and `not` | no | yes |
| `true`, `false` and decimals | no | yes |
| a constant, `value <= MAX_LEVEL` | only as a validator's argument | yes |
| an enum's variant, `value == Phase.Login` | no | yes, as [phases](phase-syntax/enum-and-annotations.md#as-accepted) need |
| a number against text, `value == "abc"` | passes `check`, then generation fails without a line | a build error at the comparison |
| the order of text, `value < "m"` | builds, though Rust and JavaScript order some text differently | a build error: text takes only `==` and `!=` |
| which characters a text may hold | no | yes, see [Open](#open) |

**A rule that can't hold is a build error.** All of these build today without a
warning:

- a range that's empty, `IntRange(min = 10, max = 2)`;
- a condition without `value` that's false, `assert(1 == 2, …)`;
- a field's default that the field's own validators refuse.

## What it costs

The same checks on eight fields, as firmware. Only what happens to a failure
differs:

| A failed check | Cortex-M4 | Cortex-M0 | RV32IMC | Allocations, valid / refused |
|---|---|---|---|---|
| becomes text on the heap, as today | 3,920 | 4,176 | 5,650 | 8 / 5 |
| is reported by its number | 593 | 659 | 789 | 0 / 0 |
| has its message written to a fixed buffer | 2,686 | 3,188 | 3,848 | 0 / 0 |

Bytes of flash, with Rust 1.99.1, `opt-level = "z"` and LTO. The programs are
written by hand in the shape a generator would write, since generated code still
needs `std`
([comline-rust#83](https://github.com/ComlineProject/comline-rust/issues/83)).

- **One generated function covers all three.** It hands each failure to whoever
  runs the check, and the place stays on the stack until someone prints it. The
  names here aren't final:

    ```rust
    pub trait Validate {
        /// Hands each failed check to `report`, which says whether to go on.
        fn check(&self, report: &mut impl Report) -> ControlFlow<()>;

        /// Every failed check, in words. Needs `alloc`.
        fn validate(&self) -> Result<(), ValidationErrors>;
    }
    ```

- **The checks themselves need neither `std` nor `alloc`.** Only a list of
  failures does.
- **A minimum stops counting when it's reached.** Today `NonEmpty` counts all of a
  1,000,000-character text, in 41 µs, to learn that there's at least one.

## In the editor

Inside a `validate` block, hover and signature help show nothing today. They
should cover:

- **hover** on `assert`, `validate`, `value`, `params` and what follows them;
- **signature help** for `assert(condition, message)`, and for a validator's
  parameters where it's used, as in `MinChars(min = 2)`;
- **completion** of a struct's fields after `value.`, in a message too.

## What's stored

- **Most of this needs no new [IR format](ir-migrations/index.md).** A condition
  already stores `value.low` as a path, and an argument already stores its
  annotations.
- **Richer conditions and a missing message do need one.** It's one after format
  4, so that [core#319](https://github.com/ComlineProject/core/issues/319) isn't
  held up. It can be the one that [Platforms](platforms.md) and Errors need.
- **Versions already stored keep `{value.name}` in their messages,** and
  generators keep filling it in for them.

## Alternatives considered

| Alternative | Why not |
|---|---|
| A `validate` block inside a struct | a second place to write rules, for what `for` already covers |
| Traits in schemas, or matching on a type at run time | the type is known when code is generated, so there's nothing left to match |
| More kinds of assert, such as `assert_range` | each is a comparison under another name; the gaps are in the condition |
| Regular expressions | engines differ between languages, so one schema would accept different text in each |
| Collect every failure when decoding | nobody reads the list, and a peer can make it expensive |
| Name the place in a message, as `type.name`, `field.name` or `path` | the failure already carries it, and `type.name` reads as the type's name |

## Open

1. **An `optional` field that's absent in a condition.** Suggested: the assert is
   skipped, as an absent field's own checks are today. A rule such as "an email or
   a phone number" would also need a way to ask whether a field is there.
2. **What a failed check leaves behind when decoding.**
   [Observing connections](observing-connections.md#failures-codes-and-facts-not-text)
   keeps a code for each decode failure, and a tool finds the rest by decoding the
   frame again. For a validator that code is `Other`, which says nothing. The
   suggestion is a code of its own, and the check's number, for a log that didn't
   keep the frame.
3. **How a set of characters is written,** for a username of `a` to `z`, digits
   and `_`.
4. **Turning off the sender's checks.** `validate_on_decode` only covers what's
   received.

## Order of work

1. **The bugs, which stand on their own:** core#379, core#380, core#381,
   [core#382](https://github.com/ComlineProject/core/issues/382) (an f-string
   loses the space between two placeholders), comline-rust#202 and
   comline-rust#203.
2. **core, without a new format:** a struct's fields, comparisons checked when
   building, and rules that can't hold.
3. **runtime, generation and comline-rust:** failures handed to whoever runs the
   check, the place in front of the message, stopping at the first failure, and
   checking before sending.
4. **core, with the format after 4:** richer conditions and optional messages.
5. **comline-typescript:** core#96, following these rules.
6. **language-server:** hover, signature help and completion.
7. **Docs:** the validators guide and design,
   [`validate_on_decode`](../reference/package/user-configuration.md#validate_on_decode),
   and the [benchmarks](validator-benchmarks.md), which measure `"first"` and
   `"collect"`.
