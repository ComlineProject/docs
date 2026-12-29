# What an enum is

Status: **under discussion** · Raised by
[values of any type](https://github.com/ComlineProject/docs/pull/306) · Extends the wire numbers of
[core#127](https://github.com/ComlineProject/core/issues/127) to enums

**The question:** an enum's variant has a name, and some formats send a number for
it. Where does that number come from, can an author choose it, and what is a
variant in each language?

**Recommended:** a variant has a name and a number, by the
[rules that protocols and functions already follow](../reference/versioning.md#number):

1. **[Every variant has a number](#1-every-variant-has-a-number).** Comline assigns
   it, starting from its position, and it never changes once released.
2. **[`@id` chooses it](#2-id-chooses-it),** for numbers someone else decided.
3. **[A variant is never an integer in a schema](#3-a-variant-is-never-an-integer-in-a-schema),**
   whatever a language makes of it.
4. **[Editors always show the number](#4-editors-always-show-the-number),** and where
   it comes from.

None of this is built. Whether a variant can carry data is a separate question,
in [Tagged unions](tagged-unions/index.md).

## Today

```ids
enum Language {
    Dutch
    English
}
```

A variant is a name with no number of its own. What travels depends on the format:

| Format | Sends for `English` |
|---|---|
| `json@1`, `msgpack@1` | `"English"` |
| `comline.packed@1`, the default | `1`, its position counted from 0 |

A position isn't written anywhere, so an edit can change it. Insert `French`
between the two, and an old program reading `1` gets `English` where `French` was
meant. Nothing fails: the value is just wrong. Comline reports the change as major,
but it can't be avoided other than by adding at the end.

`@id` on a variant is a syntax error today.

## 1. Every variant has a number

Protocols and functions had this same problem, and it's solved for them: each gets
a number that Comline assigns once and keeps in the version's facts. Variants get
one by the same rules, unique in their enum:

- **A first version numbers from 0,** in the order written. So a number starts as
  the position.
- **A release fixes it.** A variant that moves afterwards keeps its number.
- **A new variant** gets the next number above every one the enum has ever had.
- **A removed variant's number is never reused.**

| | Position, before → after inserting `French` | Number, before → after |
|---|---|---|
| `Dutch` | 0 → 0 | 0 → 0 |
| `French` | new: 1 | new: 2 |
| `English` | **1 → 2** | 1 → 1 |

An old program that receives `2` doesn't know it, and refuses it. No annotation is
needed for this.

### In formats

A format says how it identifies a variant, in its `enum_variants` fact. A new value,
`by_id`, sends the number, as `calls = by_id` does for functions:

| `enum_variants` | Sends | Reordering is |
|---|---|---|
| `by_name` | the name | no change |
| `by_index` | the position | major |
| `by_id` (new) | the number | no change |

**`comline.packed@1` keeps sending the position,** since a released format doesn't
change its meaning. A `comline.packed@2` would send the number. Until a variant
moves, the two write the same bytes for an enum with no `@id`.

## 2. `@id` chooses it

```ids
/// Minecraft's handshake sends 1, 2 or 3.
enum NextState {
    @id = 1
    Status

    @id = 2
    Login

    @id = 3
    Transfer
}
```

- **It's for numbers someone else decided:** an existing protocol, a device, a C
  header. An enum of your own doesn't need it.
- **The rules are those of `@id` on a function:** 0 to 65535, unique in the enum,
  and an id that belonged to another variant in an earlier release is refused.
- **Only some variants can have one.** The others are assigned numbers that skip
  the ids taken. They never count on from the variant above, as C's do.
- **A packet format can require it,** as a packet envelope can for functions. A
  format that sends the position or the name ignores it, and the build should warn
  that it does.

## 3. A variant is never an integer in a schema

The number is how a format or a language represents the variant. It isn't the
variant's value:

```ids
const FALLBACK: Language = Language::English   // fine
const NUMBER: u8 = Language::English           // error: not an integer
const TITLE_MAX: u8 = 32

struct Page {
    title: char[max TITLE_MAX]                 // fine
    body: char[max FALLBACK]                   // error: not an integer
}
```

(Constants of an enum's type are proposed in
[values of any type](https://github.com/ComlineProject/docs/pull/306).)

So each language can use what suits it, and a constant or a default has whatever
type the enum has there:

| Language | `Language` | `const FALLBACK: Language` |
|---|---|---|
| Rust | `enum` | `pub const FALLBACK: Language = Language::English;` |
| TypeScript | an object of strings, and their type | `export const FALLBACK: Language = Language.English;` |
| C | `enum`, whose variants are `int` | `#define FALLBACK LANGUAGE_ENGLISH` |

Rust and TypeScript have generators. C is here because it's the hardest case:

```c
typedef enum Language {
    LANGUAGE_DUTCH = 0,
    LANGUAGE_ENGLISH = 1,
} Language;

#define FALLBACK LANGUAGE_ENGLISH
```

- **The numbers are the variants' own,** so they're stable across releases, and
  the same in every language that has them.
- **C accepts any `int` as a `Language`.** A decoder has to check what it reads.
  That's true of every enum field, not only of constants.
- **`#define`, not `static const`:** C11 doesn't accept the second as a `case`.

## 4. Editors always show the number

After a release, a variant's number can't be read off the schema: it may differ
from the position, and nothing in the file says so. So the tooltip **always** shows
both, also when they were inferred. Today, pointing at a variant shows nothing.

An enum nobody numbered by hand:

> `Language::English`
>
> number **1**, assigned by Comline · position **2**
>
> `comline.packed@1` sends the position, **2**

A variant that isn't released yet:

> `Language::French`
>
> number **2**, assigned by Comline, may change until it's released · position **1**
>
> `comline.packed@1` sends the position, **1**

One with an `@id`:

> `NextState::Login`
>
> number **2**, from `@id` · position **1**
>
> `comline.packed@2` sends the number, **2**

- **The third line appears when the package's format sends a number,** and says
  which one. For a format that sends names there's nothing to say.
- **The enum's own tooltip** lists the number beside each variant.
- **Protocols and functions get the same,** as their numbers are just as invisible.
- **Generated documentation** shows them too.

Core already works the numbers out for a working tree without writing anything, for
`comline generation`. The language server would ask the same function, so it can't
disagree with a build.

**A first step needs none of the rest:** showing the position, which exists today and
is what the default format sends.

## What it costs

| Part | What changes |
|---|---|
| Schema grammar | annotations on a variant, which [phases](phase-syntax/enum-and-annotations.md) (`@initial`) need too |
| Frozen format | a new version, to keep a variant's annotations. `@open` on an enum needs the same ([core#155](https://github.com/ComlineProject/core/issues/155)) |
| Version facts | each enum's numbers, and the retired ones |
| Specification | `enum_variants = by_id`, and `comline.packed@2` with its vectors |
| Generators and runtimes | the number in the encoding, and in enums of languages that have them |
| Version comparison | a changed number is major under `by_id`, as it is for functions |

The new frozen format is worth sharing with
[values of any type](https://github.com/ComlineProject/docs/pull/306), whose struct values need one
as well.

## Alternatives

- **The position, unless `@id` states a number.** Simpler: the file says it all,
  with no history to consult. But the silent shift stays for every enum without
  `@id`, and enums would follow a different rule from functions.
- **`Status = 1`,** as in C. Shorter, but it reads as if the variant were the
  integer, and it would be a second way to write what `@id` writes.
- **Names only,** with no numbers. The packed format has to send something short, and
  existing packet protocols can't be described.

## Open

- **Data on variants.** This page assumes there is none, and that "one of several
  shapes" is a `union`, the leaning in [Tagged unions](tagged-unions/index.md). If
  variants could carry data, a constant of an enum's type would be a struct with a
  tag in C, not an `int`.
- **`comline.packed@2` as the default.** Recommended: yes, for new packages, once
  the runtimes have it.
- **Negative and larger numbers.** A C header may have `-1`, or values above 65535.
  Recommended: keep to functions' range until someone needs more.
- **Flags** (`READ | WRITE`). A set of variants is a different type from one variant.
  Not covered here.
