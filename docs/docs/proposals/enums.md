# What an enum is

Status: **under discussion** · Raised by
[values of any type](https://github.com/ComlineProject/docs/pull/306) · Related:
[core#126](https://github.com/ComlineProject/core/issues/126) (unions) and
[core#127](https://github.com/ComlineProject/core/issues/127) (function ids)

**The question:** an enum's variant has a name, and some formats send a number for
it. Where does that number come from, can an author choose it, and what is a
variant in each language?

**Recommended:** a variant has a name and a number, and the schema file alone says
what both are.

1. **[The number is the position, unless `@id` states it](#1-the-number-is-the-position-unless-id-states-it).**
2. **[The build says when a number changes](#2-the-build-says-when-a-number-changes),**
   and offers to write the `@id`s that keep it.
3. **[A variant is never an integer in a schema](#3-a-variant-is-never-an-integer-in-a-schema),**
   whatever a language makes of it.
4. **[Editors always show the number](#4-editors-always-show-the-number),** also when
   it was inferred.

None of this is built. Whether a variant can carry data is a separate question,
in [Tagged unions](tagged-unions/index.md).

## Today

```ids
enum Language {
    Dutch
    English
}
```

What travels depends on the format:

| Format | Sends for `English` |
|---|---|
| `json@1`, `msgpack@1` | `"English"` |
| `comline.packed@1`, the default | `1`, its position counted from 0 |

A position isn't written anywhere, so an edit can change it. Insert `French`
between the two, and `English` goes from 1 to 2:

- **On a connection,** nothing is misread, but the two versions can't talk. The
  build reports a breaking change, and the default handshake refuses the older
  program.
- **Anywhere else,** such as a file, a queue or a protocol with
  `@handshake = "none"`, an old program reads `French` as `English`, and nothing
  says so.

The only way out is to add variants at the end. `@id` on a variant is a syntax
error.

## 1. The number is the position, unless `@id` states it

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

`@id` is for two cases: numbers someone else decided, as here, and an enum whose
order should be free to change:

```ids
enum Language {
    @id = 0
    Dutch

    @id = 2
    French

    @id = 1
    English
}
```

- **All the variants of an enum have an `@id`, or none do.** In a mix, a variant's
  number would depend on its neighbours again. The error offers the next free
  number for each one missing.
- **Ids are 0 to 65535 and unique in the enum,** as a function's are in its
  protocol.
- **Writing the current positions as `@id`s changes nothing,** on the wire or in
  generated code. From then on the order is free.

### In formats

**`comline.packed@1` sends the number.** That is the position for every enum
without `@id`s, so no bytes change for a schema that exists today. No new format is
needed either: before 1.0, a format may be
[extended in place](../conduct/phases.md#early-days) when its vectors and every
runtime change with it.

Formats that send names aren't affected.

## 2. The build says when a number changes

Comline keeps every release, so a build can compare with the last one:

| Since the last release | The build reports |
|---|---|
| a variant's number changed: it moved, or its `@id` was edited | major where a format sends numbers, a patch elsewhere |
| a variant has a new name and the same number | major, naming both: a rename and a different variant in its place look the same |
| a new variant has the number of one that an earlier release removed | a warning that names both |
| variants were reordered, and all have `@id`s | nothing, unless a field uses `= default` |

- **For a variant that moved, it offers the `@id`s that keep the old numbers.** It
  never writes them by itself, which was
  [decided for functions](https://github.com/ComlineProject/core/issues/127).
- **The history only checks.** Without it, the numbers are still right. The build
  just can't warn.
- **`= default` means the first variant,** so reordering changes a default even
  when no number moves. Today nothing reports it. It should count as a changed
  default, which is a patch.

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

- **These are the variants' own numbers,** the same ones a format sends. A variant
  never has two.
- **C accepts any `int` as a `Language`.** A decoder has to check what it reads.
  That's true of every enum field, not only of constants.
- **`#define`, not `static const`:** C11 doesn't accept the second as a `case`.

## 4. Editors always show the number

Counting lines to find a variant's number is easy to get wrong, so the tooltip
**always** shows it, and where it comes from:

> `Language::English`
>
> number **1**, from its position

> `NextState::Login`
>
> number **2**, from `@id`

- **The enum's own tooltip** lists the number beside each variant, and so does the
  generated documentation.
- **It needs no build and no history,** as the file says it all. So it's right while
  typing, and for an enum of a dependency.

Today, pointing at a variant shows nothing. Showing the position needs nothing else
on this page, so it can come first.

## Why not the rule functions have

Protocols and functions get their numbers
[another way](../reference/versioning.md#number): Comline assigns each one once,
keeps it in the package's history, and never changes it after a release. An earlier
draft of this page proposed that for enums too. Variants could then be reordered
without writing any `@id`.

Trying that rule with protocols and functions, on comline 0.2.0, showed why it
doesn't suit enums:

| Case | What happened | For an enum |
|---|---|---|
| The same source, generated without its `.comline/` | Two functions got each other's numbers. The default handshake accepted the connection, and calling `b` ran `c`. It now compares [what each number stands for](../reference/versioning.md#identity), so the call fails instead | Worse: a value in a file has no handshake at all |
| A protocol renamed in the same release that adds a function | Its functions were numbered again from their positions. Old calls can't reach them, since the protocol's own number is new | An enum has no number of its own, so old values would be misread |
| `@id = 1` written after a release that gave 1 to another function | Refused | A released enum could never take on numbers someone else decided |
| A declaration from a dependency | Its numbers are in the dependency's history, which a generator isn't given | A dependency's enum couldn't be encoded |

**What the recommended rule costs instead:** to reorder an enum after a release, its
author writes an `@id` on every variant.

## What it costs

| Part | What changes |
|---|---|
| Schema grammar | annotations on a variant, which [phases](phase-syntax/enum-and-annotations.md) (`@initial`) need too |
| Frozen format | a new version, to keep a variant's annotations. `@open` on an enum needs the same ([core#155](https://github.com/ComlineProject/core/issues/155)) |
| Version comparison | compares numbers instead of positions, and notices `= default` |
| Size limits | a variant's largest size comes from the largest number, not from how many there are |
| Specification | `comline.packed@1`'s definition, and vectors with `@id`s |
| Generators and runtimes | the number in the packed encoding, and in enums of languages that have them |

The new frozen format is worth sharing with
[values of any type](https://github.com/ComlineProject/docs/pull/306), whose struct values need one
as well.

## Alternatives

- **Numbers from the history,** as [above](#why-not-the-rule-functions-have).
- **`Status = 1`,** as in C. Shorter, but it reads as if the variant were the
  integer, and it would be a second way to write what `@id` writes.
- **Names only,** with no numbers. The packed format has to send something short, and
  existing packet protocols can't be described.

## Open

- **Data on variants.** This page assumes there is none, and that "one of several
  shapes" is a `union`, the leaning in [Tagged unions](tagged-unions/index.md). If
  variants could carry data, a constant of an enum's type would be a struct with a
  tag in C, not an `int`.
- **Union members and errors** are sent by position too, with the same problem.
  Recommended: the same rule, decided together with tagged unions.
- **Negative and larger numbers.** A C header may have `-1`, or values above 65535.
  Recommended: keep to functions' range until someone needs more.
- **Flags** (`READ | WRITE`). A set of variants is a different type from one variant.
  Not covered here.
