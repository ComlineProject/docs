# Platforms

Status: **accepted** · decided 2026-12-23, not built yet · The section on
[structs that hold themselves](#structs-that-hold-themselves) is a later draft ·
Tracked in [core#373](https://github.com/ComlineProject/core/issues/373) · Raised by
[runtime#199](https://github.com/ComlineProject/runtime/issues/199) · Builds on
[bounds on types](../design/type-bounds.md) and
[granular `@unverified`](shared-vocabulary/granular-unverified.md) · Replaces
the size part of [Transports](transports.md), and includes
[core#202](https://github.com/ComlineProject/core/issues/202)

**The question:** a schema's maxima decide how large its messages can get, but
a small chip or a datagram only takes so much. How does a package say where it
has to work, how is that proven before anything ships, and how does its author
see, and accept, that a change drops support for one of those places?

This page uses the words accepted in
[Proposal E](guarantee-marker/waives-one-marker.md): `@waives` for today's
`@unverified`, and `accept_waivers` for `accept_unverified`.

## Where things stand

- **Types have a worst case.** With a
  [maximum](../guides/idl/types.md#bounds) on every string and list, core
  computes the most bytes a type takes in each official format, apart from
  [two kinds](#what-has-to-exist-first).
- **Nothing compares it with a limit.** Bounds on types decided that the build
  [should](../design/type-bounds.md#whats-checked-and-where);
  [core#202](https://github.com/ComlineProject/core/issues/202) tracks it.
- **The limit is the transport's, set in host code:** 16 MiB by default, and
  32,767 bytes where `usize` is 16 bits
  ([runtime#198](https://github.com/ComlineProject/runtime/pull/198), open).
  TypeScript's connection has no limit yet
  ([comline-typescript#80](https://github.com/ComlineProject/comline-typescript/issues/80)).
- **So a mismatch is found late,** when someone sends a message that is too
  large. It fails with `FrameTooLarge`, and on a byte stream the receiving end
  has to close the connection.
- **Losing support is silent.** Raising a maximum is reported as a breaking
  change, but not as "this no longer works on the sensor". Removing a language,
  or raising its minimum version,
  [isn't compared at all](../reference/versioning.md#manifest-configidp-changes).

## Agreed

On 2026-12-23, the first three before this page was written and the rest on its
first draft:

1. **A maximum is the same everywhere.** If it differed by platform, the type
   would differ too, and the two ends wouldn't agree on it. Instead, the
   package declares what its messages have to fit.
2. **It's checked when building, not when connecting.** A check at connection
   time finds the mismatch after both ends have shipped. A package that can get
   there has given up a guarantee.
3. **Losing support is accepted explicitly,** with a reason, as any
   [waived guarantee](../guides/idl/protocol.md#giving-up-a-guarantee) is.
4. **The names** are `platforms` and `max_message`.
5. **A drop without a reason is an error as early as possible:** in the editor,
   `check` and `build`, not only at the release.
6. **Languages follow the same rule.** Removing one is major, and raising its
   minimum version is minor.
7. **A package that declares no platform has a limit too,** and a message that
   can exceed it is an error. The limit is 4 MiB, which becomes every runtime's
   default too, instead of 16 MiB ([why](#the-default-limit)).
8. **It's stored in the IR format after format 4,** so that
   [core#319](https://github.com/ComlineProject/core/issues/319) isn't held up.
9. **Every consumer accepts a given-up fit,** as with any guarantee, and not only
   those it affects ([why](#who-accepts-it)).

The rest is how it will work. The only open questions are about
[structs that hold themselves](#still-to-decide), a section added later.

## Declaring platforms

A **platform** is a place the package has to work in: a device, or a link such
as a UDP path that carries 1,200 bytes.

```idp title="config.idp"
platforms = {
    sensor  = { max_message = 1024 }
    gateway = { max_message = 1048576 }
}
```

```ids
struct Reading {
    id: u32
    at: u64
    value: f32
}

struct Batch {
    station: char[max 32]
    readings: Reading[max 32]
}

struct Page {
    readings: Reading[max 4096]
}

// Supports both platforms: a request is at most 654 bytes.
protocol Telemetry {
    function push(batch: Batch) -> bool;
}

// A reply can be 65,549 bytes, so this one is for the gateway only.
@platforms = [gateway]
protocol History {
    function read(from: u64) -> Page;
}
```

- **`max_message` is the largest frame, in bytes.** It counts the envelope and
  not a stream's length prefix, as the runtime's `max_frame` does.
- **Names are the author's, and only labels.** They're lowercase `snake_case`,
  like a [connection set's](named-connections/index.md). What's compared is
  always the number, so two packages never have to agree on a name.
- **A protocol supports every platform** unless `@platforms` lists fewer.
- **What a protocol promises** is the smallest `max_message` among its
  platforms: no message of it is larger, in this release or a later one, until
  a release [drops](#dropping-a-platform) that promise.
- **A package that declares no platform** promises the
  [default limit](#the-default-limit), 4 MiB. It claims nothing smaller, so
  nothing smaller is lost by surprise. A message that can exceed it is an error,
  solved by smaller maxima or by declaring a platform that takes it. Declaring
  any platform replaces the default.

### Where each part goes

| What | Where | Frozen | Works like |
|---|---|---|---|
| What the package promises | `platforms`, a top-level table in `config.idp` | yes | `wire`, `connections` |
| A protocol that promises fewer | `@platforms` on the protocol | yes | `@envelope` over `wire.envelope` |
| What a consumer's device takes | `platform` on a target in `comline.toml` | no | `lang_version` |

- **Not in `settings`.** [Settings](../guides/idl/settings.md) are authoring
  policy and are never compared between versions, so a drop written there would
  go unreported.
- **Not called `targets`.** A target is already a language and its version:
  `rust#1.85.0`, `[[generate.target]]`, `comline targets`.

### The default limit

**4 MiB,** both for a package that declares no platform and for a runtime nobody
configured, where it's 16 MiB today. One number then says what an end accepts
when nobody set a limit, and what a package promises when it declares nothing.

**A schema that chooses its maximums fits.** The build compares the largest
message possible, not a typical one. With every maximum written where it's used,
ordinary replies come to:

| Reply, at its largest | `comline.packed@1` | `json@1` |
|---|---|---|
| 100 users, each with four strings | 0.4 MB | 0.6 MB |
| an article of 100,000 characters | 0.4 MB | 0.6 MB |
| 100 posts of 4,000 characters | 1.6 MB | 2.4 MB |
| 100 orders of 50 lines | 2.1 MB | 3.4 MB |
| a photo of 5 MB | 5.0 MB | 20.0 MB |

- **4 MiB takes all but the photo.** That one is large on purpose, and declaring
  a platform says so. A page of 1,000 of those users is on the edge: 3.7 MB fits
  in `comline.packed@1`, and 5.6 MB in `json@1` doesn't.
- **1 MiB would refuse the posts and the orders,** though nothing is wrong with
  them.
- **It also catches maximums nobody chose.** `string[]` builds only where a
  package-wide maximum fills in what its author left out. With the ones
  `comline new` suggests, 256 characters and 1,024 items, a list of items with
  four strings each can be 4.2 MB. Being asked about that is right.
- **None of the 20 packages measured would be refused.** They're mostly Comline's
  own examples and tests. Those that write their own maximums stay under 33 KB,
  and the largest, 1.1 MB, relies on the package-wide ones.

[gRPC](https://github.com/grpc/grpc/blob/master/include/grpc/impl/grpc_types.h)
accepts 4 MiB by default as well, though there it's compared with real messages.

**What lowering it changes**
([specification#39](https://github.com/ComlineProject/specification/issues/39)):

- **The specification,** which says 16 MiB "in every runtime", and 18 of its 24
  stream vectors, which use that number. The Rust runtime and the C ABI follow.
  TypeScript has nothing to lower: 4 MiB will be its first limit.
- **Apps that send frames between 4 and 16 MiB,** which break until they raise
  the limit at both ends. So it's better done before 1.0.
- **Not 16-bit chips.** They keep 32,767 bytes, as the specification has said
  since 0.22.
- **It's hard to raise later.** A higher default would drop support in every
  package that declares no platform. A package that needs more declares one.

## What's checked

`comline package check`, `comline package build` and the editor work out the
worst case of every message, in the package's format and envelope, and compare
it with what its protocol promises.

- **Every frame counts:** requests, one-way calls, replies and each error a
  function can return, in both directions.
- **So does the handshake.** An end's Hello lists every protocol it provides or
  calls, including ones the other end doesn't have, so it has to fit the
  package's smallest platform. A
  [`comline.handshake@2`](../reference/wire/handshakes/comline.handshake@2.md#messages)
  Hello of a `1.4.0` package takes 78 bytes, and 25 more for each protocol of
  four functions, so 37 such protocols fit in 1,024 bytes and 38 don't.
- **The size depends on the format.** The `push` above is at most 654 bytes in
  `comline.packed@1` and 2,448 in `json@1`.
- **A message with no maximum fits nowhere.** Its protocol already gives up
  `bounded_size`, with a reason and an acceptance of its own, so no second
  marker is asked for. The platform is shown as not proven, and a consumer that
  [names one](#the-consumers-side) has to accept that.
- **A size that can't be worked out fails the check**
  ([what has to exist first](#what-has-to-exist-first)).

### What the author sees

`comline inspect` shows how much room is left:

```text
protocol api::Telemetry (telemetry)
  platform fit           held
      sensor     654 of 1,024 bytes        push, request
      gateway    654 of 1,048,576 bytes    push, request
```

Raising `readings` to `Reading[max 200]` stops the build:

```text
error: `Telemetry.push` no longer fits `sensor`
  its request can be 3,343 bytes, and `sensor` takes 1,024
    batch.readings   3,202   Reading[max 200], 16 bytes each (was Reading[max 32])
    batch.station      130   char[max 32]
    envelope            11
  it still fits `gateway`
  help: `Reading[max 55]` would fit
```

- **One error per message,** naming each platform it no longer fits. The largest
  parts come first, with what they were in the last release, then the largest
  maximum that would fit.
- **In the editor** it's on the declaration that grew, with a quick fix for each
  way out below. A quick fix leaves the reason empty, which is an error too, so
  it never accepts anything by itself.

There are three ways out:

| To | The author writes | Who accepts it |
|---|---|---|
| keep the promise | a smaller maximum, or a new protocol for the larger message | nobody |
| keep `sensor` without the guarantee | [`@waives(platform_fit = "why")`](#giving-up-the-guarantee) | [every consumer](#who-accepts-it) |
| stop supporting `sensor` | [`sensor = { dropped = "why" }`](#dropping-a-platform) | the author; a consumer on `sensor` is stopped when it updates, and shown the reason |

## Structs that hold themselves

**Draft, added 2026-12-24.** This section isn't accepted yet. The rest of the
page is.

A depth limit alone rarely makes such a struct fit. The guide's example of
[`@max_depth`](../guides/idl/annotations.md#max_depth) is a comment with its
replies:

```ids
@max_depth = 8
struct Comment {
    text: char[max 500]
    replies: Comment[max 20]
}
```

Each level can have 20 times as many comments as the one above it:

| Levels | Comments, at most | Largest size in `comline.packed@1` |
|---|---|---|
| 1 | 1 | 2 KB |
| 2 | 21 | 42 KB |
| 3 | 421 | 843 KB |
| 4 | 8,421 | 17 MB |
| 8 | 1,347,368,421 | 2.7 TB |

So the check would refuse a reply with one of these, though nobody means to send
a billion comments. With 20 replies, 3 levels are all that fit in 4 MiB. With the
maximums `comline new` suggests, 256 characters and 1,024 items, it's 2.

**A limit on the total closes that gap:**

```ids
@max_depth = 8
@max_total = 1000
struct Comment {
    text: char[max 500]
    replies: Comment[max 20]
}
```

A comment then holds at most 1,000 comments, itself included, however they're
nested. At its largest that's 2 MB, so it fits. Both limits apply:

| A thread of | Result |
|---|---|
| 1,000 comments, 4 levels deep | accepted |
| 1,001 comments, 4 levels deep | refused: more than 1,000 in total |
| 9 comments, each a reply to the one before | refused: more than 8 levels deep |

### How the total works

- **It counts every value of that struct inside the outermost one,** as
  `@max_depth` counts levels. In a list of 50 threads each has its own 1,000, so
  a type's size doesn't depend on where it's used.
- **It counts nothing else.** Other maximums still multiply: 1,000 folders with
  up to 100 files each are 100,000 files.
- **Both ends check it,** while encoding and while decoding. The 1,001st comment
  is refused before it's read. The bytes on the wire don't change.
- **It's only needed where the depth limit isn't enough.** A struct that already
  fits doesn't need one.
- **`@max_depth` stays required.** Otherwise 1,000 comments could be a chain 1,000
  levels deep, and each level takes stack to decode.
- **The largest size** is the smaller of two numbers: what the depth allows, and
  the total times the largest single value. Commas in JSON and lists of 128 items
  or more can make that slightly larger than any real value, which the catalog
  marks as an `upper_bound`.
- **On a struct that can't hold itself it's an error,** because it would do
  nothing there.
- **Changing it changes the type,** so it's a breaking change, as with any
  maximum.
- **The IR format doesn't change.** The frozen schema already keeps annotations it
  doesn't know: `@max_total = 1000` builds today, and nothing reads it.

The error suggests the largest total that fits:

```text
error: `Forum.thread` can exceed the default limit
  its reply can be 2,698,778,947,274 bytes, and the limit is 4,194,304
    Comment   up to 1,347,368,421 in 8 levels, 2,003 bytes each
  help: `@max_total = 2094` on `Comment` would fit
```

**A size too large to count has to be refused as well.** Above 2^64 bytes core
gives no number, as for a type with no maximum, and those ask for
[nothing more](#whats-checked). With the maximums `comline new` suggests, a
comment gets there at 7 levels.

### It also limits memory

A small message can take a lot of memory to decode. An empty comment is 2 bytes,
so a valid 4 MiB message can hold 2,097,152 of them. In Rust they take 100.7 MB,
24 times the message. With the total, the 1,001st is refused, after 0.05 MB.

Counting costs little: about 1% more time to decode 1,000 comments, and 3% more
to encode them.

### Other ways to make it fit

| Instead of a total | Why not |
|---|---|
| Fewer levels or replies | 20 replies only fit with 3 levels, and 8 levels only with 2 replies. A thread can be deep in one place and wide in another |
| `@waives(platform_fit = "why")` | every consumer has to accept it, and the reply can still be far too large |
| Not checking such structs | the promise that no message is larger would fail for the largest ones |
| A total without a depth limit | a long chain would run out of stack |
| A limit in bytes | the same comment would pass in one format and be refused in another |
| Taking the number from the platform | the type would then differ by platform, which [point 1](#agreed) rules out |
| A flat list, where each comment names its parent | works today, and stays a good choice. But the app rebuilds the tree itself, and a wrong parent decodes without an error |

### Still to decide

1. **The name.** `@max_total` reads well next to `@max_depth`. `@max_values` would
   work too.
2. **A default for the whole package,** `bounds.total.max` next to
   `bounds.depth.max`. Suggested: yes. With the maximums `comline new` suggests,
   a default of 1,024 would make a comment fit at any depth, in 1 MB.
3. **A total below the depth limit,** such as `@max_total = 5` with
   `@max_depth = 8`. Eight levels take at least eight comments, so that depth
   can't be reached and one of the numbers is wrong. Suggested: an error when the
   struct writes both, and none when one of them is the package's default.

**It has to come before the check**
([core#374](https://github.com/ComlineProject/core/issues/374)), or the check
refuses structs like this one before there's a good way out.

## Losing support

### Giving up the guarantee

**Platform fit** is a new guarantee: every message fits every platform its
protocol supports. Giving it up suits a message that could be too large, but
never is on that platform for a reason Comline can't see.

```ids
protocol Telemetry {
    @waives(platform_fit = "only the relay sends over 32 readings, never a sensor")
    function push(batch: Batch) -> bool;
}
```

It works as the other guarantees do: a build error without the marker, frozen
with its reason, a major change, and accepted by [every consumer](#who-accepts-it).
Two things are particular to it:

- **Its scopes are the protocol and the function.** A message's size is a sum,
  so no single field is the cause.
- **It's pinned to a size.** With no chain of types to name, the pin is one
  quoted token that says how large the message can get. `comline deps accept`
  writes it. A message that shrinks still matches, and one that grows past the
  size asks again.

```idp
accept_waivers = {
    Telemetry = {
        platform_fit = [["Telemetry.push request, 3343 bytes"]]
    }
}
```

#### Who accepts it

Say `Telemetry.push` can now be 3,343 bytes, and its author gave up
`platform_fit` for `sensor`, which takes 1,024. Two others use `Telemetry`: a
gateway that takes 1 MiB, where every message still fits, and a sensor, where
one might not. Both have to accept it.

- **Asking only the sensor would be quieter,** but Comline only knows it is one if
  its `comline.toml` names the platform. If it doesn't, it finds out on the
  device. For the gateway, accepting costs one `comline deps accept`.
- **Apps have to be asked too.** Today only a package that depends on this one
  is, in its `config.idp`. An app that just has a `comline.toml` gets a warning
  and its code anyway, whichever guarantee is given up
  ([cli#222](https://github.com/ComlineProject/cli/issues/222)). An app on a
  device can well be one of those, so this guarantee needs that fixed first.

### Dropping a platform

Support is **dropped** when a protocol promised a size in the last release and
no longer does. The build compares promises, not names. Renaming a platform, or
removing one that a smaller one still covers, loses no support, so no reason is
asked for.

| Since the last release | Where the reason goes |
|---|---|
| a platform was removed | `sensor = { dropped = "why" }` |
| its `max_message` went up, or it replaces a smaller default | `sensor = { max_message = 4096 raised = "why" }` |
| a protocol stopped supporting it | `@dropped(sensor = "why")` on the protocol |

- **Without a reason it's an error,** in the editor, `check` and `build`, as a
  guarantee given up without `@waives` is. Deleting the `sensor` line
  doesn't get around it, because the last release still has it.
- **The reason sits next to its cause,** as granular `@unverified` decided for
  [package settings](shared-vocabulary/granular-unverified.md#package-default-causes-acknowledged-next-to-the-cause).
  Reviewers see it in the diff, and consumers get it with the release.
- **A reason counts once.** One that was already in the last release doesn't
  cover raising the number again.
- **After the release the line can go,** or stay as a record for consumers who
  skip that release.
- **A release made before platforms existed promised nothing,** so nothing can
  be dropped from it. An existing package gives no reasons the first time.

### The release

`comline package release` sums up what's lost, and asks:

```text
This release drops support:
  sensor (1,024 bytes)   "the 2 KiB boards are discontinued"
      Telemetry.push can now be 3,343 bytes
Still supported: gateway (1,048,576 bytes)
1.4.0 -> 2.0.0 (major)
Release 2.0.0? [y/N]
```

- **The default is no.** Without a terminal it refuses (exit `2`) unless
  `--yes`, as releasing `1.0` does. `--yes` answers the question. It doesn't
  replace the reason, which the build has already required.
- **One line per platform,** with its largest message and a count of the
  others.
- **If nothing is lost, nothing is asked.**
- **The same summary** is in the output of `package build`, in `store diff` and
  in the changelog of `comline doc`.

### Versions

| Change | Bump |
|---|---|
| a platform added, or a `max_message` lowered | minor |
| support dropped, in any of the ways above | major |
| a platform renamed, or removed while a smaller one covers it | major: consumers pick it by name, as with a connection set |
| `platform_fit` given up | major |
| `platform_fit` restored | minor |
| a reason changed | patch |

Raising a maximum is already major, so most drops don't change the bump. They
change what it says. Some growth isn't major today: a function or an error
added at the end, or an optional field under `json@1`. The promise catches
those.

**Dropping support and giving up `platform_fit` move the protocol's
[line](../reference/versioning.md#line),** even when no maximum changed. The
handshake compares lines, so a sensor on the older release is refused when it
connects. Otherwise it could connect and then be sent a message it can't take,
after a larger error was added, or an optional field under `json@1`: neither
moves a line by itself. On one line, then, messages only grow and promises only
tighten, so any two releases on it can take each other's messages.

## The consumer's side

```toml title="comline.toml"
[[generate.target]]
language = "rust"
platform = "sensor"
```

`platform` names one of the package's platforms, or gives the size the consumer
has: `platform = { max_message = 2048 }`. A limit on the way, such as a proxy's,
goes here too.

- **A named platform generates the protocols that support it.** Here that
  leaves out `History`: it isn't in the sensor's Hello, so the gateway can't
  call it.
- **With a size, every protocol has to promise that much or less.** One that
  doesn't is an error naming it. As with `lang_version`, more room is fine and
  less isn't, even if today's messages would fit. Under `json@1`, a newer peer
  can send a field this version doesn't know, up to what's promised. To leave a
  protocol out, name a platform, or narrow what the side calls once
  [comline-rust#141](https://github.com/ComlineProject/comline-rust/issues/141)
  is built.
- **Going below is a give-up with a reason,** written as
  [`validate_on_decode`'s](../reference/package/user-configuration.md#validate_on_decode)
  is: `platform = { max_message = 512, waives = "why" }`. A protocol that gave
  up `platform_fit`, or has no maximum, takes the same:
  `platform = { name = "sensor", waives = "why" }`.
- **The generated connection takes its frame limit from the platform,** so the
  runtime and the build use the same number. Without `platform`, the limit is
  the default, or the largest promise when that's higher.

**If nobody names the chip,** generated Rust can still catch it. It carries the
promise as a compile-time check against the largest allocation the chip can make:

```rust
const _: () = assert!(
    PROMISED <= isize::MAX as u64,
    "this package's messages don't fit this chip",
);
```

Tried on `avr-none`: a promise of 1,024 bytes compiles, and one of 16 MiB is
refused. The check can't use the runtime's default limit. A package can promise
more than that, and would then compile nowhere. The compiler only knows what the
chip's `usize` allows, not how much memory it has, so this backs `platform` up
rather than replacing it.

### Nothing changes on the wire

Peers don't need to exchange their limits. A changed maximum and
[a drop](#versions) each move the protocol's line, so the handshake refuses a
peer from the other side of one. And code Comline generated can't build a
message larger than its protocol promises.

- **The exceptions gave something up:** `platform_fit`, `bounded_size`, or
  `schema_agreement`, where nothing compares the maxima.
- **A Hello has no line.** An older release with more protocols can send a longer
  one than this release promises. That fails while connecting, before any call.
- **The frame limit still guards the rest.** A message that's too large, from a
  peer that isn't generated or doesn't follow the rules, is refused before
  anything is allocated for it, as today.
- **The check when connecting** that bounds on types decided stays, for a limit
  set by hand in host code.

### Dependencies

- **A type counts wherever it comes from.** If a dependency's type grows until
  a message no longer fits, the error shows the path to it.
- **A dependency's protocols promise what the dependency declared.** A
  consumer's `platform` is checked against them as well when they're generated.

## Languages

`code_generation.languages` is the same kind of promise: the build proves it,
and consumers rely on it. Yet dropping one is recorded and never compared. The
rule for platforms covers it too:

```idp
code_generation = {
    languages = {
        rust#1.90.0 = { raised = "why" }
        typescript#5.0 = { dropped = "why" }
    }
}
```

Both show in the release summary. Removing a language is major, since its
consumers can't generate the next version. Raising a minimum is minor: the wire
is the same, and a newer toolchain is enough.

## What has to exist first

- **Sizes for envelopes and handshakes,** as rules with vectors in the
  specification's catalog. Only formats have them today.
- **Sizes for unions, and for enums with fields.** The catalog has none, as no
  generator writes them. Until it does, a message that reaches one can't be
  shown to fit.
- **The last release, in `check` and the editor.** Both compile the package
  without looking at its history, so today only `build` could notice a drop. A
  clone without `.comline/` has no release to compare with, and has to say so
  rather than pass quietly.
- **A stored form.** The platforms, each protocol's promise and the reasons are
  frozen, which takes an IR format change.

Small chips need more than this proposal: generated Rust that builds without
`std` ([comline-rust#83](https://github.com/ComlineProject/comline-rust/issues/83)),
and on 16-bit ones a `serde` whose `alloc` compiles (runtime#199). Until then,
platforms are useful for links and proxies with a limit.

## Later: memory

`max_message` limits what's sent, not what a value takes once decoded. An
absent `optional f64[4096]` is 1 byte on the wire and 32 KiB in Rust
([bounds, issue 18](type-bounds/max-only.md#issues-and-resolutions)). So a
package that fits `sensor` can still run out of memory on it.

Bounds on types decided on a memory budget per target, and core computes no
memory sizes yet. When it does, `memory` would be a second number on a platform.
[Target constraints](systems-software.md#target-constraints) (no allocator, no
floating point, a stack budget) could join it. Each would be compared on its
own, and loosening any of them would drop support.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Maxima that differ by platform | different types at each end, so the peers don't agree |
| Checking only when connecting | finds it after both ends have shipped |
| One number, with no names | can't say who loses support, and a protocol can't leave a platform out |
| Official platforms, such as `avr` | one name would cover chips with 2 KiB of memory and with 8 KiB. Presets could come later |
| A size per transport, as [Transports](transports.md) has it | a device has one limit whichever transport it uses, and a schema's author often doesn't know the transport |
| Only asking at the release | leaves nothing to review, and `--yes` skips it |
| Exchanging limits in the handshake | a wire change that only helps protocols that gave the guarantee up |

## Order of work

1. **Specification:** sizes for envelopes and handshakes; `platform_fit` in the
   catalog, with compiler cases; the 4 MiB default
   ([specification#39](https://github.com/ComlineProject/specification/issues/39)),
   which doesn't need the rest.
2. **core:** `platforms` and `@platforms`, each message's worst case, and the
   check. This settles core#202.
3. **core, with the IR format:** freeze the promises and reasons, compare them
   with the last release, and require a reason for a drop.
4. **cli and language-server:** the errors, in `check` and in the editor as you
   type; `inspect`; and the release summary and question.
5. **Generators and runtimes:** `platform` in `comline.toml`, the connection's
   limit, and Rust's compile-time check.
6. **language-server:** the room left on hover, and the quick fixes.
7. **Languages:** the same rule for `code_generation.languages`.
