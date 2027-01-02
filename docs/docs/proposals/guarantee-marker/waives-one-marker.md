# Proposal E — `@waives`, one marker

Status: **accepted** · decided 2026-12-23 · the rename is built, lifting a
default maximum isn't yet · Puts the word of
[Proposal A](waives.md) on the marker of [Proposal C](unverified.md), and lets
it lift a default maximum · Replaces
[*The word*](../shared-vocabulary/granular-unverified.md#the-word) in granular
`@unverified` · Tracked in
[core#370](https://github.com/ComlineProject/core/issues/370) and
[core#371](https://github.com/ComlineProject/core/issues/371) · See the
[section overview](index.md) for the question A to D answer

**The idea:** call the marker what it is. `@unverified` becomes `@waives`, in
both its forms, and a waiver written right on a type also lifts a default
maximum there.

## Why the word changes

*Unverified* describes what is known about a guarantee. The marker is something
the author *does*: give the guarantee up, and say why. When C was chosen the
two mostly coincided. They no longer do, because a guarantee can be given up
with everything about it known:

| Guarantee | Given up when | Is it *unverified*? |
|---|---|---|
| `schema_agreement`, `wire_agreement` | the handshake doesn't check it | yes: the two ends may well agree |
| `wire_conformance` | the encoding ships no vectors | yes: it may well conform |
| `version_honesty` | `same_version_differs = warn` | no: the handshake sees two shapes under one version, and connects anyway |
| `bounded_size` | a string or list has no maximum | no: core knows it has none, and names each chain that leads to it |
| `platform_fit` ([Platforms](../platforms.md)) | a message is larger than a platform takes | no: core has worked out how large it can get |

Every one of them is *waived*. The guide already avoids the word: its section
is called [Giving up a guarantee](../../guides/idl/protocol.md#giving-up-a-guarantee).

### What Proposal A was rejected for

[A](waives.md) had this word, and was turned down for naming each guarantee:
that repeats what core computes, and it needed new syntax. The
[overview](index.md#two-choices-not-one) already kept the two questions apart, so
that one proposal's word could go on another's marker. The
[keyed form](../shared-vocabulary/granular-unverified.md#two-forms-at-any-scope)
has since added both, as an option. Two objections were to the word itself:

- **"It's a legal word."** It is also what checking tools call a documented
  exception with a reason: Verilator has waiver files, and so does Chef InSpec.
- **"One waives one's own right, and this one protects the consumer."** A
  requirement can be waived too, and that is the sense here. The author waives
  it, and each consumer still has to accept the waiver before it builds.

## Both forms stay

```ids
@handshake = "none"
@waives = "the 2009 gateway has no schema; its version is pinned by contract"
protocol Billing {
    function charge(cents: u64) -> bool;
}

protocol Uploads {
    function upload(@waives(bounded_size = "sized by the gateway") data: u8[]);
}
```

- **Plain** covers whatever core works out at that place. **Keyed** names each
  guarantee, and core checks the list. `annotations.waives.strict = true`
  requires the keyed form, as it does today.
- **It's a statement about what it's written on,** as `@deprecated` and
  `@idempotent` are. `@waives(bounded_size = "…")` on `data` says that `data` waives
  bounded size, which is also how the [messages](#what-changes-name) will put it.
  What it leaves behind is a *waiver*, so the noun is for what gets reported and
  accepted: the `waiver::` codes and `accept_waivers`.

That leaves one word for each part:

| | By | Where |
|---|---|---|
| a guarantee is **given up** | core, which works it out | diagnostics, `comline inspect`, the frozen set |
| a **waiver** says why | the author | the schema, or `config.idp` beside a package setting |
| the waiver is **accepted** | each consumer | `accept_waivers` in its `config.idp` |

## What changes name

| Today | Becomes |
|---|---|
| `@unverified = "…"`, `@unverified(…)` | `@waives = "…"`, `@waives(…)` |
| `unverified = …` in `config.idp` | `waives = …` |
| `accept_unverified` | `accept_waivers` |
| `annotations.unverified.allowed`, `.strict` | `annotations.waives.allowed`, `.strict` |
| `unverified::missing-marker` and the rest of that family | `waiver::missing-marker`, … |
| "`Billing` is unverified: schema agreement isn't established" | "`Billing` waives schema agreement" |

Two uses of the word are accurate, and stay:

- **`Client::new_unverified`, `Server::serve_unverified`** and their
  counterparts in each runtime. The handshake was skipped, so that connection
  *is* unverified.
- **`generation::unverified-version`**, for a language version its generator
  hasn't been tested with.

There is no alias and no deprecation, as with [envelopes](../envelopes.md). An
old spelling left behind can't lose a guarantee, because each one stops the
build:

- `@unverified` is then an annotation Comline doesn't know, so whatever the
  protocol gives up has no marker, which is an error;
- `unverified` in `config.idp` and `accept_unverified` are unknown keys, which
  are errors too.

**Stored versions keep their bytes and hashes.** Since the envelope rename, core
maps a new name to the one the store holds, so this needs no new IR format.
[Format 4](../ir-migrations/format-4.md) then rewrites the stored names and
removes that mapping, which is why the rename should come before it.

## A waiver can lift a default maximum

A package can set a
[default maximum](../../guides/idl/settings.md#default-maximums) for its strings
and lists. A marker does nothing about it today:

```ids
settings {
    bounds.string.max = 64
}

struct Note {
    @unverified = "sized by the gateway"
    body: string    // still 64, and a warning: "gives nothing up"
}
```

Taking the limit off that one field needs a preset with `bounds.mode = replace`,
then `@settings = Open` and the marker, both on the field. For a word that only
describes, doing nothing is fair. Waiving is an act, and whoever writes `@waives`
on `body` means its limit to go.

> **The rule:** a waiver written right on a type lifts that type's default
> maximums. Anywhere wider, it only acknowledges.

| A waiver on | Lifts a default maximum |
|---|---|
| a field, an argument, a `type` alias | yes |
| a struct, an error, a function, a protocol, the package | no |

```ids
settings {
    bounds.string.max = 64
}

struct Note {
    title: string              // 64

    @waives = "sized by the gateway"
    body: string               // no maximum

    @waives(bounded_size = "the gateway caps names")
    authors: string[max 8]     // 8 strings, each with no maximum
}
```

- **Only defaults.** A maximum written in the type always stays.
- **Only the type written there.** On a field of type `Blob` or `Note` it changes
  nothing inside them. Those limits belong to their own declarations, and a
  dependency's to the dependency.
- **Never from wider.** A protocol marked for its `@handshake = "none"` keeps its
  size limits today. If its waiver lifted defaults too, it would lose them
  without anyone meaning it.
- **Not the depth default.** `bounds.depth.max` belongs to a struct, and a waiver
  on a struct is about everything in it. A preset still changes that one.
- **A return goes through an alias.** A marker can't sit on a return, so an
  unlimited one is a marked alias, returned.
- **Settings still decide who may.** With
  `struct.field.annotations.waives.allowed = false`, a waiver on a field is an
  error, so a package can keep its defaults firm.

A position's maximum then comes from the first of these, which adds one step to
[the order decided for bounds](../../design/type-bounds.md#no-unbounded-value):

1. the type as written;
2. a waiver right on it, which says there is none;
3. a default from `settings`.

A position left with none needs a waiver on it, or somewhere on the way to it,
as today.

### Why it's safe

The [invariant](../shared-vocabulary/granular-unverified.md#the-safety-invariant)
holds, because lifting only ever *adds* to what is given up:

- the lifted position is one more unbounded value, which core computes, chains
  and freezes like any other, acknowledged right where it is;
- it is a major change, and every consumer has to accept it.

So a marker still never subtracts from what core computes. What changes is that
it no longer *only* acknowledges.

**When upgrading,** a marker that draws the "gives nothing up" warning today, on
a field with a default, starts to lift it. The build reports the major change.

**Tests come first.** Neither the
[oracle](https://github.com/ComlineProject/core/issues/223) nor the
specification's compiler cases use a default maximum today, so nothing would
catch a mistake in this rule. Both need them before it is built.

## Options considered

| | Assessment |
|---|---|
| Keep `@unverified` | accurate for three guarantees of five, and [Platforms](../platforms.md) adds another it doesn't describe |
| `@waive` | an order, where the other annotations describe their declaration |
| `@waiver` | names what the marker leaves behind, not what the author does |
| `@waived` | reads as if the protocol were what is waived |
| `@waives`, only acknowledging | the smaller change, but it leaves in place a limit its author believes is gone |
| `@waives`, lifting a default where it sits on the type | **chosen** |
| `@waives`, lifting from any scope | a protocol waived for its handshake would lose its size limits |
| Only the keyed form | already rejected in [granular `@unverified`](../shared-vocabulary/granular-unverified.md#options-considered), and the plain form is the convenient one |

## Order of work

1. **The rename** ([core#370](https://github.com/ComlineProject/core/issues/370)):
   the specification, then core and what is built on it.
2. **Format 4** ([core#319](https://github.com/ComlineProject/core/issues/319)),
   which stores the new names.
3. **Lifting a default** ([core#371](https://github.com/ComlineProject/core/issues/371)):
   the tests above, then the rule. It waits for format 4, whose step is proven by
   comparing the stores of an old build and a new one. A rule that changed between
   the two would show up there as a difference.
