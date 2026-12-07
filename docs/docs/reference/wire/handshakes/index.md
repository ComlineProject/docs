# Handshakes

What two ends exchange when a connection opens, before the first call:
`comline.handshake@2`, the default, which checks compatibility, and `comline.handshake@1`, which
checks identity.

`comline.handshake@2` is the default where all of a package's protocols are on
`comline.call@3`, which is every package that takes the defaults. It runs one
handshake per connection, so a package whose protocols can't share one
(one on `jsonrpc@1`, `comline.call@2` or a lockstep envelope, say, or one naming
another handshake) gets `comline.handshake@1` for every protocol that names none, as
before. A package's `wire.handshake` in `config.idp` overrides both. See
[Defaults before `comline.handshake@2`](#defaults-before-comlinehandshake2) for what the change
of default means for a released package.

## Official handshakes

| Name | Does | Gives up |
| --- | --- | --- |
| `comline.handshake@2` (the default) | exchanges each version's facts, and decides by each protocol's line | nothing, unless `same_version_differs = warn`: then version honesty |
| `comline.handshake@1` | exchanges and checks schema, format and envelope | nothing |
| `none` | sends and checks nothing | schema agreement and wire agreement |

`none` is the absence of a handshake, so it is not declared anywhere.

## Usage resolution

A protocol's `@handshake` is picked first, then its package's `wire.handshake` in `config.idp`, then the official default
(`comline.handshake@2`, or `comline.handshake@1` in a package whose protocols can't all run `comline.handshake@2`):

```ids title="usage_resolution.ids"
@handshake = "com.acme.hello@1"
protocol Gateway { /* ... */ }
```

A handshake that takes [parameters](comline.handshake@2.md#parameters) is written as a dictionary
instead, its name under `name`, as `@envelope` does. The plain name is shorthand
for a dictionary with only a name:

```ids
@handshake = { name = "comline.handshake@2", newer_consumer = refuse }
protocol Gateway { /* ... */ }
```

```title="config.idp"
wire = { handshake = { name = "comline.handshake@2" scope = "package" } }
```

A protocol's own `@handshake` replaces the package's whole: the two aren't
merged.

## Defaults before `comline.handshake@2`

Until `comline.handshake@2` became the default, a protocol that named no handshake ran
`comline.handshake@1`, on `comline.call@2`. A version built then is read as it was built:
its facts record the wire entries it used, and one built before they were
recorded reads as `comline.call@2` and `comline.handshake@1`, never as today's defaults.

So a package that takes the defaults shows a wire change on its first build
after the change: each protocol's envelope and handshake change, its line
moves, and the next release takes a breaking bump (a minor one in 0.x). A
peer built from an older release refuses it, as it would any wire change.

To keep the old wire instead, state it in `config.idp`:

```idp
wire = { envelope = "comline.call@2" handshake = "comline.handshake@1" }
```

A package that states them sees no change: not in its IR, its facts or its
version. Either can also be stated on its own, per protocol, with
`@envelope` and `@handshake`.
