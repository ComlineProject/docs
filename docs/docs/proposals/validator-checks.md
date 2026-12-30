# Validator checks

Status: **under discussion** · the outline [agreed](#agreed) 2026-12-24, and what
a validator promises 2026-12-31, nothing built · Would change how generated code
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

**Where rules go**

- Rules stay in validators. A struct doesn't get a `validate` block of its own. A
  validator for a struct reads the struct's fields through `value`.
- A struct's declaration doesn't take `@validators` for now. A rule for a whole
  struct goes on an alias of it.

**When they're checked**

- `@validators` on an argument runs, as it does on a field.
- A connection decodes a whole message, then checks it once, and stops at the
  first failure. `validate()` still lists all of them.
- A type that a program decodes itself still checks itself.
- Checks before sending can't be turned off. A setting for that can come when
  someone needs one.

**What a failure says**

- A value that a validator refuses leaves a code of its own in the log, and the
  number of the check that failed.
- The place is printed in front of a message, so a message doesn't name it.
  `value.name` goes.
- A message can be left out. What's printed then is a sentence for people, not
  the condition.

**What a condition can say**

- An assert that reads an absent `optional` field is skipped. `has(value.email)`
  asks whether the field is there.
- `Chars`, a new validator in std, takes a set of characters written with spaces
  between its items: `Chars(only = "a-z 0-9 _")`, or `Chars(without = "space")`.
  `control` names every control character.
- Conditions gain parentheses, `not`, `true`, `false`, decimals, constants and
  enum variants. They can't calculate for now.
- Mixing `and` with `or` needs parentheses.
- A rule that can never pass is a build error.

On 2026-12-31:

**What a validator promises**

- It's a promise between both sides, not a local check: it means exactly the same in
  every language. Shared test values, some that must pass and some that must fail,
  prove it for each generator.
- The handshake doesn't compare validators for now. Two sides whose validators
  differ still connect, and a refused value leaves its code in the log.

The rest of this page says how that works. Details that aren't in this list are
suggestions.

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
- **An absent `optional` field skips the assert that reads it,** as it skips its
  own checks today. If `end` is optional and isn't there,
  `assert(value.start <= value.end, …)` passes. The whole assert is skipped, even
  when only one side of an `and` reads the field, so rules that don't depend on
  each other go in asserts of their own.
- **`has(…)` asks whether an `optional` field is there,** as in
  [protovalidate](https://protovalidate.com/cel/logic-and-conditions/):

    ```ids
    assert(has(value.email) or has(value.phone), "needs an email or a phone number")
    ```

    It's false when any step of the path is absent. An assert that asks for a field
    and also reads it, or something in it, is a build error: without the field the
    whole assert is skipped, so asking does nothing.
- **An alias carries the rule wherever it's used:** in fields, list items,
  arguments and returns. Its weakness is that a plain `Range` isn't checked, and
  nothing says so. Allowing `@validators` on the struct's declaration would fix
  that, and adding it later breaks no schema.

## Sets of characters

```ids
@validators = [MinChars(min = 3), Chars(only = "a-z 0-9 _")]
type Username = char[max 16]

@validators = [Chars(without = "control")]
type DisplayName = char[max 32]
```

```text
username: may only contain a-z, 0-9 and _
display_name: must not contain control characters
```

`only` lists what a text may contain, and `without` what it must not. A set is
written as items with spaces between them:

| Item | Stands for |
|---|---|
| `_` | that character |
| `a-z` | a range: inside `a-z`, `A-Z` or `0-9`, or between two characters beyond ASCII. `A-z` is a build error, because it also lets `[`, `^` and four other signs through |
| `space`, `tab`, `newline`, `return`, `quote` | what can't be seen, or can't be typed in a text |
| `symbols` | all 32 signs of ASCII |
| `control` | every control character, tabs and newlines included. It's a safe name to have, because [Unicode never changes that list](https://www.unicode.org/policies/stability_policy.html) |
| `U+200B` | a character by its number. This one is the zero-width space: it can't be seen either, but isn't a control character |

- **Anything else is a build error where it's written:** an unknown name, a
  character listed twice (`a-z a-z` was probably meant as `a-z A-Z`), or a set
  copied from a regular expression, such as `a-z0-9_`.
- **In a condition it's `value.chars in "a-z 0-9 _"`,** or
  `value.chars not in "space"`, true when none of them is there.
  `not (value.chars in …)` is easy to confuse with that, but only says that at
  least one is outside the set, so it's a build error.
- **Both parameters are `optional`,** which a validator's can't be today. An assert
  that reads one that isn't given is skipped, as with an absent field. `Chars()`
  with neither would check nothing, so it's a build error.
- **It works on a single `char` too,** and on an array of an alias of one once
  that's text again
  ([core#383](https://github.com/ComlineProject/core/issues/383)).
- **A check takes 26 to 68 bytes of flash for each field,** for the sets above on
  the chips [below](#what-it-costs), and allocates nothing.
- **[Platforms](platforms.md) could use it later.** Text from an ASCII set takes 1
  byte a character, not up to 4, so `char[max 32]` would count as 33 bytes instead
  of 130.

**Is a set enough?** AWS's API definitions
([botocore](https://pypi.org/project/botocore/) 1.45.8) have 8,815 text types with
a pattern, its resource names left out:

| The pattern is | Share | Here |
|---|---|---|
| one set of characters, with or without a length | 40% | `Chars`, `only` for 86% of them and `without` for 14% |
| a layout, such as a URL, a date or a UUID | 28% | a type of its own, or plain text |
| anything | 10% | nothing to check |
| a set, with another for the first or last character | 7% | not covered |
| a set with the letters of every language | 7% | not covered: that list grows with each Unicode version, so Rust and JavaScript could disagree |
| a fixed start, then a set | 6% | not covered |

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

**Checks before sending always run.** `validate_on_decode` only covers what's
received, and the sender has no such setting. They have to wait for the
[cheaper checks](#what-it-costs), or sending gets several times slower: encoding
10,000 names in `comline.packed@1` takes about 105 µs on one x86-64 machine,
today's checks on them about 600 µs, and the same checks written by hand in the
proposed shape about 17 µs.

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
- **A connection decodes the whole message first, then checks it once.** Today a
  nested struct is checked while it's decoded, and again with the struct around
  it. Decoding a team of 100 people from `comline.packed@1` takes 8.3 µs on the
  same machine. Today's checks bring that to 32 µs, with about 800 more
  allocations. One check afterwards, written by hand in the proposed shape, brings
  it to 8.5 µs, with none.
- **The price is that a bad message is decoded to the end,** even when its first
  field is refused.

## What a refused value leaves behind

[Observing connections](observing-connections.md#failures-codes-and-facts-not-text)
keeps a code for each decode failure. When a validator refuses a value, that code
is `Other` today, "the value refused itself".

- **A validator's refusal gets its own code, with the number of the check.** As an
  error next to `BoundExceeded`, it fits the 4 bytes that `RuntimeError` keeps to.
- **The number is for a log without the frame.** The log already has the function,
  so a tool can look up the field and the assert in the stored version. With the
  frame, it can also show the value, and which item of a list it was.
- **The number counts all the checks of the request or the reply,** those of
  nested types included. One number is then enough, even when a nested type comes
  from another package.
- **It's never sent.** A caller whose request is refused hears a fault, as today.
- **It can't come from the decoder,** whose errors are small on purpose: one more
  byte slowed decoding small values by 17%
  ([runtime#178](https://github.com/ComlineProject/runtime/pull/178)). That's the
  other reason to decode first and check afterwards.
- **core fixes the order of the checks,** so every language reports the same first
  failure, and a number means the same check in all of them.
- **A program whose own value is refused before it's sent** gets the same code and
  number, from the call that it made. `validate()` says it in words.
- **A type that a program decodes itself** reports a failure as text, as when a web
  handler reads JSON into a generated struct. The text gains the whole place: not
  `first must be at least 2 characters`, but
  `people[1].first: must have at least 2 characters`.

## Messages

```ids
assert(value.length >= params.min)
assert(value.length >= params.min, f"a name needs {params.min} letters or more")
```

```text
people[1].first: must have at least 2 characters
people[1].first: a name needs 2 letters or more
```

- **The place is printed in front of every message.** A failure already carries
  it separately, so a message that names it says it twice.
- **`value.name` goes,** because it would hide a field called `name`. std's
  messages change with it.
- **A message can be left out.** The condition is then printed as a sentence, with
  the validator's parameters filled in. std's validators can leave theirs out.

    | Condition | Printed |
    |---|---|
    | `value.length > 0` | must not be empty |
    | `value >= 1 and value <= 12` | must be from 1 to 12 |
    | `value != Phase.Login and value != Phase.Closed` | must not be Login or Closed |
    | `value.low <= value.high` | `low` must be at most `high` |
    | `has(value.email) or has(value.phone)` | needs `email` or `phone` |
    | `not has(value.card) or has(value.address)` | needs `address` when `card` is there |
    | `value.chars not in "space newline"` | must not contain spaces or newlines |

- **A sentence never shows the refused value,** which could be a password. A
  message can, when its author writes `{value.low}`.
- **core writes the sentences,** so a log, every language and the editor say the
  same. Nothing is stored for them.
- **A condition that gives no clear sentence needs a message,** such as one with an
  `and` inside an `or`. Leaving it out is a build error.
- **A message is only for whoever reads the failure.** It's never sent, so
  changing it is a patch
  ([core#380](https://github.com/ComlineProject/core/issues/380)).
- **Its placeholders are checked when building**
  ([core#381](https://github.com/ComlineProject/core/issues/381)). It can only
  print an `optional` field that its condition reads, because any other could be
  absent.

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
| a `char` against a character, `value == "a"` | passes `check`, then generation fails without a line | yes, with `==` and `!=` |
| which characters a text may or must not contain | no | `value.chars in "a-z 0-9 _"`, `value.chars not in "space"` |
| whether an `optional` field is there | no | `has(value.email)` |

**A condition can't calculate for now.** Languages differ in what happens when a
sum gets too large. So "at most 30 nights" between two dates can't be written yet.

**A rule that can never pass is a build error.** All of these build today without a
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
| is written as a sentence to a fixed buffer | 1,490 | 1,864 | 1,964 | 0 / 0 |

Bytes of flash, with Rust 1.99.1, `opt-level = "z"` and LTO. The programs are
written by hand in the shape a generator would write, since generated code still
needs `std`
([comline-rust#83](https://github.com/ComlineProject/comline-rust/issues/83)).
The sentences are finished when the code is generated, so the chip only adds the
place. Doing that with Rust's own formatting would take 2,702, 3,204 and 3,864
bytes.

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

- **`validate_first()` goes,** because `check` can stop at the first failure.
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
- **Richer conditions and a missing message do need one,** and so do sets of
  characters, `has(…)` and optional parameters. It's one after format 4, so that
  [core#319](https://github.com/ComlineProject/core/issues/319) isn't held up. It
  can be the one that [Platforms](platforms.md) and Errors need.
- **Versions already stored keep `{value.name}` in their messages,** and
  generators keep filling it in for them.

## Alternatives considered

| Alternative | Why not |
|---|---|
| A `validate` block inside a struct | a second place to write rules, for what `for` already covers |
| Traits in schemas, or matching on a type at run time | the type is known when code is generated, so there's nothing left to match |
| More kinds of assert, such as `assert_range` | each is a comparison under another name; the gaps are in the condition |
| Regular expressions | engines differ between languages, and a failed pattern can't say what's wrong; the portable subset, [RFC 9485](https://www.rfc-editor.org/rfc/rfc9485.html), settles only the first |
| A set as in a regular expression's brackets, `"a-z0-9_"` | a space in it is easy to miss, and `-` has to come first or last |
| A set as a list, `["a".."z", "0".."9", "_"]` | it needs lists as arguments, and `..` was [easy to misread](type-bounds/index.md#misreadings-a-spelling-must-avoid) in bounds |
| Named sets joined, `f"{LOWER}{DIGITS}_"` | the message prints the whole alphabet |
| Collect every failure when decoding | nobody reads the list, and a peer can make it expensive |
| Check each field as it's decoded | the check's number would have to fit in the decoder's errors, and that slows down every small message |
| Print the condition when there's no message | `value.length >= 2` is written for the schema's author, not for whoever reads the failure |
| Calculate in a condition, as in `value.end - value.start <= 30` | languages differ in what happens when a sum gets too large |
| Read an absent field as zero or empty text | a missing `end` would fail `start <= end` |
| A setting that turns off the sender's checks | nobody has needed one, and a receiver that checks refuses the message anyway |
| Name the place in a message, as `type.name`, `field.name` or `path` | the failure already carries it, and `type.name` reads as the type's name |

## Order of work

1. **The bugs, which stand on their own:** core#379, core#380, core#381,
   [core#382](https://github.com/ComlineProject/core/issues/382) (an f-string
   loses the space between two placeholders), core#383, comline-rust#202 and
   comline-rust#203.
2. **core, without a new format:** a struct's fields, comparisons checked when
   building, rules that can never pass, and the order of the checks.
3. **runtime, generation and comline-rust:** failures handed to whoever runs the
   check, the place in front of the message, decoding first and checking once, and
   the code and number of a refused value. Checking before sending comes last,
   once a check is cheap.
4. **core, with the format after 4:** richer conditions, sets of characters with
   std's `Chars`, `has(…)`, optional parameters, and optional messages with the
   sentences that stand in for them.
5. **comline-typescript:** core#96, following these rules.
6. **language-server:** hover, signature help and completion.
7. **Docs:** the validators guide and design,
   [`validate_on_decode`](../reference/package/user-configuration.md#validate_on_decode),
   and the [benchmarks](validator-benchmarks.md), which measure `"first"` and
   `"collect"`.
