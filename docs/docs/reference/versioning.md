# Versioning rules

Comline versions a package **automatically**: the version comes from what
changed, not from a field you write. There is no version in the manifest; it
lives in the [content-addressable store](../guides/ir/cas.md).

## Builds and releases

**Builds** record history; **releases** are the versions consumers see.

- **`comline package build`** compares the schemas against the last *release* and
  records a build under a pre-release version: the release it leads to, plus
  a count of builds since the last release. After `0.1.0`, a build adding a
  feature is `0.1.1-dev.1`; a breaking change in the next build makes it
  `0.2.0-dev.2`. The build reports the next release and what calls for it.
  Changes that cancel out between releases cancel out in the bump too. A build
  that changes nothing adds no commit.
- **`comline package release`** builds, then creates the version from the **highest
  bump since the last release**. It records the computed bump, the applied
  one and any reason with the release. The first release is `0.1.0`.
- **`--raise <level> --reason "…"`** releases a higher bump than the schema
  shows, for a behaviour change it can't express. A raise the changes already
  reach is recorded as covered, its reason kept as a note. The bump is never
  lowered.
- **`comline package release 1.0`** makes a `0.x` package stable, after saying what
  that commits to.

`comline store diff <old> <new>` runs the same comparison between any two stored
versions, builds or releases, on demand.

## Before 1.0

Versions follow [SemVer](https://semver.org/), with Cargo's convention before
1.0: while the version is `0.x`, the minor plays the part of the major.

| Change | `0.x` | `1.0` and later |
| --- | --- | --- |
| breaking | `0.3.2` → `0.4.0` | `1.3.2` → `2.0.0` |
| new feature | `0.3.2` → `0.3.3` | `1.3.2` → `1.4.0` |
| modification | `0.3.2` → `0.3.3` | `1.3.2` → `1.3.3` |

Histories from before builds and releases were separate keep their versions,
which all count as releases; from a `0.0.z` release the next one is `0.1.0`.

## Schema changes

A build compares each version of the package with the last release and takes
the **largest** bump among the changes. Breaking means **wire or names**: an
old peer and a new one can no longer exchange messages, or a name consumers
refer to (a type, member, alias, constant, generated error variant, protocol
or namespace) disappears.

Types are compared **after resolving aliases**, each version through its own.
Schema files are paired by **namespace**, so adding or reordering files
doesn't compare the wrong schemas; a file that only exists on one side counts
as its declarations being added or removed.

### Rules that depend on the wire

Some changes break one format and not another. The comparison doesn't list
formats: it reads the facts each wire entry's **profile** states (the official
ones are in `core_stdlib/packages/comline/profiles/`, proven by the runtime's
conformance vectors) and applies the **strictest** among the wire entries in
play.

- **In play:** each protocol's envelope (its `@envelope`, else the package's
  `wire.envelope`, else `comline.call@3`; `comline.call@2` for a version built before
  that was the default) and the package's format (`wire.format`,
  else `json@1` under JSON-RPC, else `comline.packed@1`), in both versions compared.
  A package without protocols has its defaults in play.
- **Unknown wire entries:** one whose profile the comparison can't read (any
  third-party one, for now) counts as the strictest.

| Fact | Lenient value | Strict value |
| --- | --- | --- |
| `struct_fields` | `by_name` (`json@1`) | `by_position` (`comline.packed@1`, `msgpack@1`) |
| `unknown_field` / `missing_optional` | `ignored` / `absent` (`json@1`) | `rejected` (`comline.packed@1`, `msgpack@1`) |
| `enum_variants` | `by_name` (`json@1`, `msgpack@1`) | `by_index` (`comline.packed@1`) |
| `calls` (per protocol) | `by_name` (`jsonrpc@1`) | `by_index` (`comline.call@1`, `comline.call@2`) |
| `errors` | `by_name` (no official envelope yet) | `by_ordinal` (every official envelope) |

### Fields (structs and error bodies)

| Change | Bump |
| --- | --- |
| add an optional field | **minor** where every format keys fields by name, ignores an unknown field and accepts a missing optional one (`json@1`); **major** otherwise (`comline.packed@1`, `msgpack@1`), reported as *added optional field* |
| add a required field | major |
| remove a field, optional or not | major |
| required → optional, or optional → required | major |
| reorder fields | none where fields travel by name; major where they travel by position |
| change the type (after resolving aliases) | major, including widening |
| swap the type for an equivalent alias, either way, or one alias for another with the same target | patch, reported as *same type, respelled* |
| change the default | patch |
| change a field's docstring | patch |

### Enums

| Change | Bump |
| --- | --- |
| add a variant at the end | minor (an old reader can't decode it, so a peer mustn't send it to one) |
| insert a variant before others, or reorder | none where variants travel by name; major where they travel by index (`comline.packed@1`) |
| remove or rename a variant | major (a rename is reported as one) |

### Protocols and functions

| Change | Bump |
| --- | --- |
| add a function at the end | minor |
| insert a function before others, or reorder | major where the protocol's envelope calls by index (`comline.call@1`, `comline.call@2`); none where it calls by name (`jsonrpc@1`) or by number (`calls = by_id`); a new function is minor |
| remove a function | major |
| rename, add, remove or reorder an argument | major |
| change the return type, or switch between one-way and request/response | major |
| respell an argument or return type through an equivalent alias | patch |
| add an error to `!` | minor (an old client receives it as `Remote`) |
| remove an error from `!` | major (a generated error variant disappears) |
| `@envelope` or `@handshake` changes (compared by meaning: writing out the default isn't a change) | major, except a handshake's [policies](wire/handshakes/comline.handshake@2.md#hashing-and-changing-them) |
| a guarantee given up (`@unverified`, or one more joining the set) | major |
| a given-up guarantee restored | minor (a patch for version honesty, which only `comline.handshake@2`'s `same_version_differs` gives up today) |
| the `@unverified` reason changed | patch |
| `@id` changed so the protocol's or function's [number](#number) moves | major where the envelope calls by number (`calls = by_id`); patch elsewhere |
| `@id` written out as the number the item already has, or dropped (it keeps its number) | patch |
| `@timeout_ms`, `@idempotent` or an annotation Comline doesn't know changed | patch |
| a function's docstring changed | patch |
| a protocol renamed (one removed, one added with the same functions) | major, reported as a rename |

### Errors

| Change | Bump |
| --- | --- |
| append a new error | minor |
| insert, remove or reorder local errors so that an ordinal changes | major where errors travel by ordinal (every official envelope) |
| change the fields | as for fields |
| change the message | patch |

### Constants, aliases and validators

| Change | Bump |
| --- | --- |
| add a constant, alias or validator | minor |
| remove one | major |
| change a constant's type | major |
| change a constant's value | by what it reaches: a validator argument, *validation tightened* (major); only field defaults, patch; nothing on the wire, minor |
| change an alias's target | major, at the alias and at every use |
| change a validator's declaration (targets, parameters or body) | major |
| a field's **effective validators** change other than by removal | major, reported as *validation tightened* |
| validators only removed from a field | minor (*validation loosened*) |

A field's effective validators are its own plus those on its alias chain, so
switching a field to an alias that carries `@validators` tightens it.

### Annotations, documentation and the package

| Change | Bump |
| --- | --- |
| `@deprecated` added | minor |
| `@deprecated` removed, or its message changed | patch |
| any docstring, on a declaration or a member | patch |
| `@settings`, or a `settings` block | none |
| a namespace (schema file) renamed (one removed, one added with the same declarations) | major, reported as a rename |

### Dependencies

A dependency counts only as far as the package **reaches** into it: the types
its own declarations use or re-export (fields, arguments, returns, errors,
aliases, validators, imports), and everything those use in turn. That part is
compared with the same rules, and the build lists its changes under the
dependency. A change anywhere else in the dependency doesn't move the
version.

Not implemented yet: `@open` enums (enums don't carry annotations in the
frozen IR yet; [runtime#17](https://github.com/ComlineProject/runtime/issues/17)),
validator arguments resolved against their defaults when comparing effective
sets, and facts for third-party wire entries (they count as the strictest until
each version records their facts). Bumps stay advisory until
`comline.handshake@2` checks compatibility at the handshake
([core#119](https://github.com/ComlineProject/core/issues/119)).

## Manifest (`config.idp`) changes

Once the frozen config is recorded in a commit, changes to it can also move the
version — but only the parts that describe the schema API:

| Unit | Change | Bump |
| --- | --- | --- |
| `wire.format`, `wire.envelope` | changed | **major** |
| `id` | changed | **major**: it names another package. Adding one where there was none is no change |
| `SpecificationVersion` | changed | **none** by itself: the compiled schema doesn't depend on the [edition](#editions), so what a move changes in it carries its own bump |
| `Dependency` | added, removed, or version changed | **patch** on its own: what the package uses of it is compared by reach (above) |
| `CodeGeneration` | a language that stays names another [`generator`](../guides/codegen/generating-code.md#naming-the-generator), its first one, or none | **patch**: the package's promises come from its schemas, whichever generator reads them |
| `CodeGeneration` | added / removed / `lang_version` changed | **none** — recorded, never diffed. It is a tooling-capability list, orthogonal to the wire format. |
| `PublishRegistry` | any | **none** — publish metadata |
| `Namespace` | changed | **not a bump** — renaming the package is a new package |

`comline package build` and `comline store diff` print every change: the package's own,
each dependency's within reach, the config's, and the bump they call for.

## Editions

A package's `config.idp` names the edition of the schema language its files
are written in: `specification_version = 1`. Edition 1 is the language at
1.0, and the only edition so far.

- **Every package names one.** Leaving it out, or naming an edition this
  Comline doesn't know, is an error (`edition::missing`, `edition::unknown`)
  pointing at the line, with a fix. `comline package new` writes the newest.
- **A change that would break schemas already written ships in a new
  edition:** a keyword or type renamed or removed, a default changed. A
  package keeps its edition's behaviour until it moves.
- **Editions mix.** Each package is compiled under its own edition, and the
  compiled schema doesn't depend on it, so a package depends on packages
  written in any edition, and its dependents never see which one it uses.
- **Deprecation comes first.** A word an edition deprecates is a warning,
  `deprecation::<word>`, on every use, with a fix when it has a replacement;
  the editor shows it struck through. An edition that removes it makes the
  use an error, `edition::removed`.
- **Moving is `comline fix --edition N`:** it fixes what edition N deprecates
  or removes, and moves `config.idp` to N. Uses with no replacement are
  listed to change by hand, and the package stays put until they're gone.
  `comline fix` alone applies the fixes for the package's own edition.
- **No bump by itself.** Moving to another edition changes the version only
  through what it changes in the compiled schema, such as a different
  default envelope.

## Compatibility facts

Each version provides what a compatibility-checking handshake
(`comline.handshake@2`, [runtime#15](https://github.com/ComlineProject/runtime/issues/15))
needs to compare two peers. Core computes these facts; a handshake chooses
what to do with them. `comline inspect` shows them for the latest build.

| Fact | What it is |
| --- | --- |
| package id | `id` in `config.idp`: which package this is, whatever its name |
| line | per protocol: the release at which it last had a breaking change |
| since | per function: the release it first appeared in, in its protocol |
| number | per protocol (unique in the package) and per function (unique in its protocol): a `u16` wire number |
| identity | per protocol and per function: what its number stands for |
| additions | per protocol: the enum variants and errors its functions' calls gained since they were released |
| shape hash | per protocol: a hash of what it puts on the wire |
| parameter hash | per encoding: a hash of its name and parameters |

Facts are kept per protocol **path**, `namespace::Protocol`, so protocols
of the same name in two schemas each have their own. A renamed namespace or
protocol keeps its line, sinces and numbers.

### Line

A protocol's line moves to the release that carries a breaking change to it,
by the rules above. A change counts for a protocol when it changes:

- the protocol itself or one of its functions;
- a declaration the protocol reaches: the types its functions take, return
  and throw, what those use in turn, their validators and the constants
  those validators' arguments name, including a dependency's declarations,
  as far as the protocol reaches into the dependency.

A break anywhere else in the package leaves the line alone. A change to the
package's `wire.format`, `wire.envelope` or `wire.handshake` (its name or its wire
parameters) moves every protocol's line. Giving up version honesty doesn't move it, since
nothing on the wire changed. Renaming a namespace or a protocol doesn't move it
either, because neither name travels. Each protocol's changes come from the diff with every
other protocol left out, so a change to a protocol of the same name in
another schema isn't its.

### Since

A function's since is the release in which it was added to its protocol. A
function removed in one release and added back in a later one starts again
from the later release.

### Number

Every protocol and function gets a `u16` **wire number**: a protocol's is
unique in the package, a function's in its protocol. An envelope that calls by
number (`calls = by_id`) addresses calls with them. The numbers live in the
version's facts, never in the schema.

- **Assigned.** A first version numbers its protocols, and each protocol
  its functions, from 0 in declaration order. After that, a new item gets
  the next number above every number its scope has ever had, retired ones
  included.
- **Bound at release.** Numbers are computed against the last release, like
  lines. What a release numbered never changes. A build after it numbers what
  it adds provisionally, so a change a later build undoes doesn't count, and
  a build that [reconciles](../guides/ir/cas.md) two Git branches renumbers
  whatever neither released.
- **Never reused.** When an item is removed, its number is retired. A
  re-added item gets a new number. A renamed protocol keeps its number.
- **Generated without a build.** `comline generation` takes the numbers from
  the last build when the schemas haven't changed since. Otherwise it works
  them out as the next `comline package build` would, against the last release and
  every retired number, and writes nothing. A package that was never built
  generates too. Like a build's, those numbers are provisional until
  `comline package release`.

**`@id = N`** (decimal, 0 to 65535) on a protocol or a function writes its
number out. It's optional: Comline numbers everything anyway.

- An `@id` wins over the assigned number. Assigned numbers skip any id
  taken this way.
- An id is unique in its scope. Two protocols with `@id = 3` fail the
  build: ``protocols `a` and `b` both have `@id = 3`: an id is unique in the
  package``.
- **Reuse guard:** an id that history shows belonged to another item fails
  the build, naming both: ``` `@id = 0` on protocol `x::Health`: 0 was
  protocol `x::Users`'s number in an earlier release ```. An older peer
  would call the other item. The item that last held a number may take it
  back.
- Dropping an `@id` keeps the item's number. Changing it to another number
  retires the old one, and it's major where calls are by number.

No envelope requires `@id`s today. An envelope whose profile demands explicit
ids may require them.

### Identity

Two builds made from the same release can each add a function, and both
functions get the next free number. An **identity** says what a number stands
for, so that a handshake can tell the two apart. It's a blake3 hash, and only
ever compared with the peer's for the same number.

- **A protocol's** is a hash of the path its number was first released under.
  A renamed namespace or protocol keeps it.
- **A function's** is a hash of its name and what its calls carry, as the
  [shape hash](#shape-hash) has them: arguments, return type, thrown errors,
  `@provider`/`@consumer` and every declaration they reach. It's taken from the
  first release that has the number under the protocol's current line, so a
  compatible change made after that release keeps it. What such a change adds is
  listed on its own, as [additions](#additions).
- **What no release has yet** is identified by what the build declares.

An identity is computed when asked for, not stored.

### Additions

After a function's identity is fixed, its calls can still gain two things that
travel by a number:

- a variant at the end of an enum, where the format writes a variant's position
  (`comline.packed@1`);
- an error the function can end with, which every official envelope sends by its
  ordinal.

Two builds can each give one number to a different variant or error, and the
function's identity is the same in both. So each protocol also lists what was
added, by **place**, which is one enum or one error:

- the place, a hash that is the same in every version on this line, even when the
  enum's schema is renamed;
- the functions whose calls carry it;
- each number added there, with an identity of its own: for a variant, a hash of
  its name, and for an error, a hash of its name and what it holds.

An enum's variants count as added when the first release whose calls carried the
enum didn't have them. The list keeps what later releases added, for as long as
the protocol's line stays: a build made from `0.1.0` can meet a `0.1.1` that added
something else. A function that no release has isn't in the list, because its
identity covers everything it carries.

Nothing else needs to be listed. Where fields or variants travel by name, the
name already says which one it is, and any other change to what a call carries
moves the line.

### Releases only

Lines and sinces always name **releases**. Before 1.0 a breaking change makes
a `0.x` minor release, so a line names a `0.x.0` version.

- A build carries the facts of the release it leads to: after `0.1.0`, a
  build with a breaking change, `0.2.0-dev.2`, gives the protocols it breaks
  the line `0.2.0`.
- Both are computed against the last release, not build by build, so a
  change a later build undoes doesn't count.
- If `comline package release` makes a different version than the builds led to (a
  raised bump, or `release 1.0`), the facts are renamed to the version
  released. A raise isn't a break, so it moves no line, but a function added
  since the last release gets the raised version as its since.

### Shape hash

The shape hash is blake3 over a canonical CBOR encoding of only what reaches
the wire:

- the format, envelope and handshake in play, by their parameter hashes;
- the functions: names, argument names and types, return type, the errors
  they throw (ordinal, name, fields) and `@provider`/`@consumer`;
- every struct, enum and error they reach, with field names, types and
  optionality and variant names.

Order counts only where it travels, as the wire profiles state:

- functions are hashed in declaration order where the envelope calls them by
  index (`calls = by_index`), and sorted by name otherwise;
- where the envelope calls by number (`calls = by_id`), the protocol's number
  and each function's are hashed too, so a moved number changes the hash and
  the order doesn't. Elsewhere numbers are left out, and the hash is what it
  was before numbers existed;
- fields and variants keep their order where the format goes by position
  (`struct_fields = by_position`, `enum_variants = by_index`), and are
  sorted by name otherwise.

A wire entry without an official profile counts as order-sensitive. So
reordering functions under `jsonrpc@1` leaves the hash alone, and under
`comline.call@2` changes it.

Aliases are resolved. Each declaration gets a number in the order it is first
reached, so type names don't count. Docstrings, spans, validators, constants,
field defaults, advisory annotations and namespaces are left out. The
namespace is in the facts' key, not in the hash. The hash is
computed when asked for, not stored.

### Parameter hash

Each format, envelope and handshake in play gets blake3 over the CBOR of its
kind, canonical name and parameters. The parameters are an envelope's
`{ name = ..., ... }` entries other than `name` and a handshake's
[wire parameters](wire/handshakes/comline.handshake@2.md#hashing-and-changing-them)
(its policies never), plus, for a wire entry the package declares in
`wire.declares`, its profile's hash. A parameter at its default is left out, so
writing out [`method_names = bare`](../guides/idl/protocol.md#json-rpc-on-a-connection)
doesn't change the hash.

### Storage

Lines, sinces and numbers need history, so each build records them in its commit as a
`facts` blob beside `config` and `docs`. The blob also records the format, envelope and
handshake each protocol used, resolved at that build, so a later change to core's
defaults can't change how the version reads. A version that recorded none was
built before `comline.call@3` and `comline.handshake@2` were the defaults, and reads as
`comline.call@2` and `comline.handshake@1` wherever it stated nothing: see
[Defaults before `comline.handshake@2`](wire/handshakes/index.md#defaults-before-comlinehandshake2). The schema blobs, `schema_ir_hash`
and generated code don't change. A version built before facts were recorded
gets them computed from its history when read, as does one recorded before
numbers were (its stored lines and sinces are kept), and recomputing a stored blob
from history gives back the same blob.

## History model

The store is an append-only chain of immutable, content-addressed commits —
git-inspired, no branches, never rewritten — so any past version stays
reproducible.

Nothing else holds this history — there is no `publish` yet — so losing
`.comline/` means the next build starts over at `0.1.0-dev.1`, with no undo.
`comline generation clean` leaves it alone. **`comline store reset`** starts a
new history, after a confirmation (or `--force`): it moves `.comline/` aside to
`.comline.format-N.bak/`, and only `comline store prune` deletes that backup. See
[the `clean` / `reset` split](../design/ir-generation.md#the-clean-reset-split).

## Design notes

The rationale, and the open questions (how far the config diff should go,
reproducibility) are in
[IR freezing & the version state](../design/ir-generation.md) and
[Consumer generation configuration](../design/consumer-generation-config.md).
