# Errors

Status: **under discussion** · the outline [agreed](#agreed) 2026-12-24,
nothing built · Would replace how generated code
[groups errors](../design/core-target-contract.md#error-grouping-decided) ·
Shares its syntax with [tagged unions](tagged-unions/index.md), and the rules
for its numbers with [protocols and functions](../reference/versioning.md#number)

**The question:** what should an `error` hold? Today it's one failure and a
sentence about it. A function that can fail in several ways lists several
errors, and a small device, debugged later from its log, has no use for the
sentence: a number is enough to look it up.

## Where things stand

- **An error is one failure,** with fields and a required `message`. A function
  that can fail in several ways lists them: `! NotFound, Denied`.
- **The list was never compared with anything else.**
  [core#17](https://github.com/ComlineProject/core/pull/17) allowed one error
  per function "for now", and
  [core#93](https://github.com/ComlineProject/core/pull/93) added the list along
  with checks on what `!` may name.
- **In Rust, handlers can't share a check.** Each function gets its own enum of
  the errors it lists, and an error doesn't convert into it. So `?` fails on a
  helper that returns `Result<(), Denied>`, in every handler.
- **An error used from another schema is generated again there,** as an
  unrelated type with the same name, in Rust and in TypeScript.
- **An error's number is its position in the schema,** and errors from other
  schemas are numbered after the schema's own. Declaring one more error
  renumbers them, which is a breaking change even when no function raises the
  new one.
- **Only generated Rust uses the message.** In TypeScript an error's message is
  its name, and JSON-RPC sends `application error` for all of them.
- **Some messages pass `check` and then don't compile in Rust:** those that print
  an enum, a struct, a list or an `optional` field.
- **The message rarely adds anything.** Of the nine in Comline's own examples
  and tests, none says more than the error's name and fields.

## Agreed

On 2026-12-24:

1. **A function raises at most one error.** `! A, B` goes.
2. **An error lists its variants,** the ways it can fail. There is always at
   least one.
3. **A variant is written on one line,** as in `Busy(retry_in: u32) = f"…"`. So
   are the members of [tagged unions](tagged-unions/index.md). Both start with a
   capital, as an enum's variants do.
4. **The message is optional,** and only for whoever reads a log. It's never
   sent. Without one, the variant is printed as words: `busy (retry in: 5)`.
5. **Errors and variants have fixed numbers,** as protocols and functions do.
6. **A failure outside the schema can have a number too,** which the program picks,
   as in `Fault::Internal(3)`. It's for the provider's own log.
7. **A log starts with a list of packages and their versions.** Each record says
   which of them it's from.
8. **`comline explain` turns a log back into words,** after `rustc --explain`.

The rest of this page is how that could work. One question still needs a decision,
[whether an error can be a value](#open).

## Variants

```ids
/// What can go wrong with a file.
error FileError {
    /// Nothing at that path.
    NotFound(path: char[max 255]) = f"no file at {self.path}"

    Denied

    /// Another call has the file open.
    Busy(retry_in: u32) = f"busy, try again in {self.retry_in} s"
}

protocol Files {
    function open(path: char[max 255]) -> u32 ! FileError;
    function remove(path: char[max 255]) -> () ! FileError;
}
```

- **A variant has a name, and optionally fields and a message.** Its fields take
  what a struct's do: `optional`, defaults, `@validators` and docstrings.
- **A variant isn't an error.** Only the error can follow `!`.
- **An error with a single failure has a variant too.** `UserError` with only
  `NotFound(id: u64)` can gain `Denied` in a minor release. If `UserNotFound`
  were a whole error, its functions would have to raise a different one, which
  breaks their callers.
- **Errors share details through a struct,** used as a variant's field.
  Generated Rust doesn't compile with one yet
  ([comline-rust#201](https://github.com/ComlineProject/comline-rust/issues/201)).
- **`! A, B` becomes a build error** that says to declare one error with both.
  Nothing is stable before 1.0, so there's no period where both forms work.
  `comline fix` can't make the change, because it can't name the new error.

**What this costs:** an error raised by several functions lists failures that
some of them never have, and a variant added for one shows up in all. In Rust, a
caller of `remove` has to handle `Busy` even if only `open` returns it. Where
that matters, the function gets an error of its own.

[WIT](https://component-model.bytecodealliance.org/design/wit.html) and
[FIDL](https://fuchsia.dev/fuchsia-src/reference/fidl/language/language) give a
function one error type too.

## The message

- **It's optional.** Without one, the variant's name and its fields are printed as
  words: `busy (retry in: 5)`. Capitals and underscores split a name, and
  abbreviations stay as they are, so `HTTPTimeout` becomes `HTTP timeout`.
- **It's for a log, not for an app's users.** An app has its own wording for
  each variant, in its users' language.
- **It's never sent,** because the reader has the schema. So it doesn't count
  towards a [message's largest size](platforms.md), and changing it is a patch.
  JSON-RPC requires a `message`, and keeps sending a fixed one.
- **Its placeholders are checked when building.** Each leads to a number, a
  boolean, text or an enum in the variant's fields. Anything else is a build
  error, including an `optional` field, which may have nothing to print.
  [core#169](https://github.com/ComlineProject/core/issues/169) asks for part of
  this.
- **It costs nothing until it's printed.** A compiled program that prints no
  error must not carry the text. Rust already works that way, so no setting per
  target is needed.

This is what the messages of 8 errors with 5 variants each cost a small
firmware, in bytes of flash, next to logging the same errors by number:

| The firmware | Cortex-M4 | Cortex-M0 | RV32IMC |
|---|---|---|---|
| handles each variant, and prints nothing | 0 | 0 | 0 |
| also logs its numbers and fields | 496 | 432 | 300 |
| also prints its message | 3,698 | 4,716 | 5,438 |

Measured with Rust 1.99.1, `opt-level = "z"` and LTO, on types written as
[below](#generated-code). The first row is as large as a program whose errors
have no text at all. In the last, 1,334, 1,948 and 2,140 bytes are Rust's own
number formatting, which firmware that prints numbers already has.

A validator's message should follow the same rule. Today generated checks build
it even when nobody reads it
([comline-rust#202](https://github.com/ComlineProject/comline-rust/issues/202)).

## Numbers

- **An error is numbered like a protocol, and a variant like a function.** An
  error's number is unique in its package, a variant's in its error.
  [The rules](../reference/versioning.md#number) are the same: assigned in
  order, bound at release and never reused. `@id = N` writes one out.
- **Only the variant's number is sent.** The function says which error it is.
  For `Busy`, the third variant, with `retry_in` 5 in `comline.packed@1`:

    | Bytes | |
    |---|---|
    | `01` | the call raised its error |
    | `02 00` | the variant's number |
    | `05 00 00 00` | `retry_in` |

- **No envelope changes its bytes.** Each carries a `u16` as it does today, or a
  `code` in JSON-RPC. Only what it counts changes, so the
  [`errors` fact](../reference/versioning.md#rules-that-depend-on-the-wire) goes from `by_ordinal` to `by_id`.
- **Nothing outside an error renumbers it.** An error from another schema or
  package keeps its type and its numbers wherever it's used.
- **A variant the caller doesn't know** arrives as `Remote` with its number, as
  an unknown error does today.
- **A narrow field goes further.** A [packet envelope](packet-dispatch/index.md)
  can carry this number in one byte, which limits how many errors a whole schema
  has. The limit would be on the variants of each error instead.

## Logging by number

A device can log an error without any text, and a tool adds the words later.
[Observing connections](observing-connections.md#failures-codes-and-facts-not-text)
decided this for the runtime's own failures. Embedded logging works this way too:
[defmt](https://defmt.ferrous-systems.com/) sends an index and the values, and
formats them on the developer's machine.

- **A log starts with a list of packages and their versions.** An error's number is
  unique in its package only, and belongs to one version of it. Generated code
  already knows both, for the handshake.
- **A record has four parts:** the package's place in that list, the error's number,
  the variant's, then the fields as `comline.packed@1`. For `Busy` that's
  `00  00 00  02 00  05 00 00 00`, 9 bytes. The sentence takes 22.
- **Generated code makes the numbers public,** and writes a record into a buffer
  the app provides, so nothing is allocated.
- **`comline explain` reads a log back,** from the packages' histories. This is a
  mock-up:

    ```text
    $ comline explain device.log
    acme.files 0.3.0, FileError.Busy: busy, try again in 5 s
    acme.radio 1.2.0, RadioError.Offline: offline (channel: 4)
    ```

    It can also look up the number of a validator's check, which a refused value
    leaves in the log ([docs#260](https://github.com/ComlineProject/docs/pull/260)).

- **A handler can fail for a reason outside the schema,** such as a database that's
  down. It returns `Fault::Internal`, and today the provider's own log only learns
  that there was a fault. With `Fault::Internal(3)` the log has the number too. The
  program picks it, so only the program's source says what 3 is. The caller hears
  the same fault as today.
- **An error that crosses a connection is in its trace.** An observer already
  gets the number with the reply that carries it, and `comline trace view` needs
  the same decoder.

## Generated code

=== ":simple-rust: Rust"

    ```rust
    pub enum FileError {
        NotFound { path: String },
        Denied,
        Busy { retry_in: u32 },
    }

    pub trait Files {
        fn open(&self, peer: &mut impl Peer, path: String) -> Result<u32, Fault<FileError>>;
        fn remove(&self, peer: &mut impl Peer, path: String) -> Result<(), Fault<FileError>>;
    }
    ```

=== ":simple-typescript: TypeScript"

    ```ts
    export class FileError extends Error {
        readonly data:
            | { kind: "NotFound"; path: string }
            | { kind: "Denied" }
            | { kind: "Busy"; retry_in: number };
    }
    ```

- **Rust:** the enum per function, the enum per protocol and the conversions
  between them go. A helper that returns `Result<_, FileError>` works with `?` in
  every handler that raises `FileError`. Functions whose failures a caller
  handles together raise the same error, which is what the enum per protocol was
  for.
- **TypeScript:** an error is one class, under its own name, and its `message` is
  the one from the schema. Today each failure is a class with `Error` added to
  its name.

## With tagged unions

An error is a [tagged union](tagged-unions/index.md) with a message on each
member. Both are written the same way, and should have the same stored form and
numbers, so they're best built together
([core#126](https://github.com/ComlineProject/core/issues/126)). Two differences
stay:

| | Tagged union | Error |
|---|---|---|
| The number is sent | inside the value | in the reply, before the fields |
| A member the reader doesn't know | is refused, unless the union is `@open` | arrives as `Remote` |

## What a change means

| Change | Bump |
|---|---|
| add a variant | minor: an older caller gets `Remote` |
| remove or rename an error or a variant | major |
| reorder variants | none |
| change a variant's fields | [as for a struct's](../reference/versioning.md#fields-structs-and-error-bodies) |
| change a variant's number with `@id` | major |
| add, change or remove a message | patch |
| a function starts raising an error | minor, as today |
| a function raises a different error, or none | major |

## What's stored

Variants change what a version stores, so they need an
[IR format](ir-migrations/index.md). It's one after format 4, so that
[core#319](https://github.com/ComlineProject/core/issues/319) isn't held up, and
it can be the one that [Platforms](platforms.md) needs. When a stored version is
migrated, each list becomes one error, with a variant for each error it had,
under the number that was sent.

Fixed numbers need no new format. They're kept with the version's facts, as
those of protocols and functions are.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Keep `! A, B` | each function's list is a type of its own, so functions share nothing |
| Name a list: `errors FileErrors = NotFound, Denied` | a second declaration for what variants already say |
| Let an error have fields or variants | two shapes to learn, and moving from one to the other breaks callers |
| Give each variant a body, as an error has today | four lines for what fits in one |
| Name the variants a function raises: `! FileError(NotFound)` | the list again: a type per function, or a promise that nothing checks |
| Drop `error`, and return an enum or a union | an envelope, a tool or `?` can't tell a failure from a result |
| Drop the message | it costs nothing unless it's printed, and a log reads better with it |
| Use the docstring as the message | it's written for developers, and has no placeholders |
| A setting that leaves text out on some targets | text that isn't printed already isn't there |
| Number by a hash of the name, as [Solidity](https://soliditylang.org/blog/2021/04/21/custom-errors/) does | 4 bytes instead of 2, and a rename changes it |
| Send the message | bytes on every failure, for text the caller can already produce |
| Print `Busy { retry_in: 5 }` when there's no message | that's Rust's notation, and a log is read by people |
| Name the package in every record | 4 bytes or more each time, as a hash, instead of 1 |

## Open

**Can an error be a value?** Today it can only follow `!`. As a field's type, in a
list or as an argument it's refused. It would help where a failure is something to
pass on, and not the end of a call:

```ids
struct Removed {                        // one answer for many files
    path: char[max 255]
    optional failure: FileError
}

struct Backup {                         // a job that says why it stopped
    files: u32
    optional failure: FileError
}

error SyncError {                       // an error that passes on another one
    Files(cause: FileError)
    Offline
}

protocol Monitor {                      // a device that reports its own errors
    function report(failure: SensorError) -> ();
}
```

**For it**

- **Other APIs need it.** AWS's definitions
  ([botocore](https://pypi.org/project/botocore/) 1.45.8) have 343 operations whose
  name starts with `Batch`, and 270 of them list why each item failed. Each has a
  type of its own for that. None reuses an error that it can raise.
- **One error per function makes it needed.** A function that can fail in its own
  way, and also passes on failures of another package, has to put that package's
  error inside its own. Otherwise it copies the other's variants.
- **An error inside an error already works,** in Rust and TypeScript, though only
  because the compiler checks an error's fields less than a struct's.

**Against it**

- **A failure can then arrive in two ways,** raised or inside an answer. Google's
  API guidelines say that APIs
  ["should not support partial errors"](https://google.aip.dev/193) for that
  reason. They make an exception for bulk operations, where they ask for the same
  error type as everywhere else.
- **A call that answers with failures has succeeded.** An observer counts it as one
  that went well.

**To settle**

1. **Where can it stand?** Suggestion: wherever a type can, except as a function's
   whole answer, because `-> FileError` is more likely a slip for `! FileError`.
   [Smithy](https://smithy.io/), the language AWS writes its APIs in, refuses that
   too, and allows the rest.
2. **What does an older program read when it doesn't know the variant?** A raised
   error reaches it as `Remote`, with the number. Inside a value, the number alone
   doesn't say how many bytes to skip, so it can't read the rest either:

    | An answer for 100 files. Three failed, one of them in a way that's new | An older program |
    |---|---|
    | the variant's number, then its fields | can't read the answer at all |
    | the number, the length of the fields, then the fields | reads all 100, and one failure as "unknown, number 3" |

    Suggestion: write the length. It's a byte or two for each failure in
    `comline.packed@1`, and nothing in JSON or MessagePack, where a reader can
    already skip what it doesn't know. An `@open` union needs the same.

It would come with tagged unions, since it's stored and sent like an `@open` one.

## Order of work

1. **Stored form** of variants and union members, in core#126.
2. **specification:** the `errors` fact's new value, a limit on variants per
   error, and vectors.
3. **core:** the grammar and its checks, the numbers, the IR format with its
   step, and the version rules.
4. **runtime:** the number in `Fault::Internal`, handed to the observer.
5. **Generators:** both languages, with public numbers and the log record.
6. **cli, language-server, doc and simulator:** show variants, and
   `comline explain`.
7. **Docs:** the guides, and the designs that number errors by position:
   [`comline.call@4`](dependency-protocols/comline.call@4.md) and
   [packet dispatch](packet-dispatch/index.md).
