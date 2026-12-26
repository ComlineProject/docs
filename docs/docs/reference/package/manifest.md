# Package Manifest (`config.idp`)

This is a package's manifest: it dictates what the package is, what it depends on,
which languages it _should_ be generated as, and the rules and wire defaults its schemas share. It
sits at the package root, beside `src/`. The [package author](index.md) owns
it, and it's frozen into every built version.

For a walk through it, see [Packages & dependencies](../../guides/packages/index.md).

```idp title="config.idp"
//! The shop's API: orders, customers and payments.
congregation shop
id = "3f2a9c41d07e4b1c8a65f2e0d91b7c34"
specification_version = 1

code_generation = {
    languages = {
        rust#1.85.0 = {}
        typescript#5.0 = {}
    }
}

wire = { format = "comline.packed@1" envelope = "comline.call@2" }

dependencies = {
    shared_types = {
        path = "../shared-types"
    }
}

settings = {
    annotations = {
        envelope = {
            allowed = true
        }
    }
}
```

## Syntax

- **The first line** is `congregation <name>`, a Comline identifier (letters,
  digits, `_`). Everything after it is `key = value`.
- **Values** are strings (`"comline.packed@1"`), integers, `true` / `false`, bare
  names, or dictionaries in braces. Entries in a dictionary are separated by
  new lines or spaces; there are no commas.
- **Keys don't take dots.** `.ids` settings blocks accept
  `validators.allowed = false`; here the same key is written with braces.
- **Comments** are `//`. `//!` lines at the top
  [document the package](../../guides/idl/docstrings.md#module-docs).

## Keys

| Key | Value | Details |
|---|---|---|
| `congregation` | the package's name | Renaming it is fine: `id` is what identifies the package. |
| `id` | 32 lowercase hex digits, random | The package's identity. `comline package new` writes it, and `comline package build` adds one to a package without it. A copy of the package must change it. Changing it is a major change. See [Compatibility facts](../versioning.md#compatibility-facts). |
| `specification_version` | an integer: `1`, the only edition so far | **Required.** The [edition](../versioning.md#editions) of the schema language the files are written in. Leaving it out, or naming an edition this Comline doesn't know, is an error with a fix that `comline fix` applies. |
| `code_generation` | `{ languages = { <language>#<version> = {} ... } }` | The languages the package can be generated as, each with the oldest toolchain its output must build on. `comline package build` checks each one. An entry can name the exact `generator` it was proven with, by `name`, `version` and `hash`. See [Language versions](../../guides/codegen/generating-code.md#language-versions) and [Naming the generator](../../guides/codegen/generating-code.md#naming-the-generator). |
| `wire` | `{ format = "..." envelope = "..." handshake = "..." declares = { ... } }`, every key optional | Everything about the wire, in one place. `format` and `envelope` are what every protocol uses unless it says otherwise: defaults `comline.packed@1` and `comline.call@3` ([Wire defaults](../../guides/packages/index.md#wire-defaults)). `handshake` is what a protocol with no `@handshake` runs before its first call: `"comline.handshake@1"`, `"comline.handshake@2"` or `"none"`, or `{ name = "comline.handshake@2" scope = "package" }` to set [its parameters](../wire/handshakes/comline.handshake@2.md#parameters); default `comline.handshake@2`, or `comline.handshake@1` in a package whose protocols aren't all on `comline.call@3` ([Giving up a guarantee](../../guides/idl/protocol.md#giving-up-a-guarantee)). `declares` is the formats, envelopes and handshakes this package defines, by name ([Wire](../../developer/extending/wire.md)). |
| `dependencies` | a dictionary of entries by name | Other packages this one imports, from a path or a git commit, each optionally pinned by `hash`, and what it accepts of their [`@unverified`](../../guides/idl/protocol.md#giving-up-a-guarantee) protocols ([`accept_unverified`](#accepting-a-dependencys-unverified-protocols)). See [Dependencies](../../guides/packages/index.md#dependencies). |
| `settings` | a dictionary, or `<dependency>::settings::<Preset>` | The package-wide authoring policy every schema starts from. See [Settings](../../guides/idl/settings.md). |
| `publish_registries` | a dictionary of registries by name | Where the package can be published. Planned; see [Publishing](../../guides/packages/index.md#publishing). |

An unknown key, a value of the wrong kind, or a dependency that doesn't
resolve fails `comline package check` and `comline package build`, and the editor reports it
as you type.

## Accepting a dependency's `@unverified` protocols

A dependency's entry accepts what its [`@unverified`](../../guides/idl/protocol.md#giving-up-a-guarantee)
protocols give up with `accept_unverified`. It is pinned to the causes: for each
protocol, each guarantee lists the **chains** to the causes it is given up
through.

```idp title="config.idp"
dependencies = {
    c = {
        path = "../c"
        accept_unverified = {
            Orders = {
                bounded_size = [
                    [c::api::Order.blob, b::api::Upload.data, a::api::Blob],
                    ["Orders.send(note)"]
                ]
                schema_agreement = [["wire.handshake = none"]]
            }
        }
    }
}
```

- **The guarantee** is `schema_agreement`, `wire_agreement`,
  `wire_conformance`, `version_honesty` or `bounded_size`. A guarantee with
  no chain is an error: leave it out instead.
- **A chain with hops** is the path from the protocol to the cause, one hop for
  each declaration: the full namespace with `::` (the package as this package
  names it, then the schema, then the type), and `.member` after the type when
  the path leaves it through a field. `c::api::Order.blob` is the field `blob`
  of `Order` in the `api` schema of `c`. Where two packages on a chain share a
  name, the package carries a short id (`a#1a2b3c4d::api::Blob`).
- **A chain with no hops** is one quoted cause token, in the spelling core
  prints: `"wire.handshake = none"` (a package setting; a protocol's own is
  `"@handshake = none"`), `"format X in pkg"` or `"envelope X in pkg"` for a
  wire entry without vectors (`in pkg` only for one a dependency declares), and
  for a value written directly in an argument, its entry, as in
  `"Orders.send(note)"`.
- **The chains are a set**, compared in any order.

Nobody writes this by hand: [`comline deps accept`](../tools/cli/index.md)
writes it, and `comline deps add` and `comline deps pin` do too, after showing
what is being accepted.

What the build does with it:

- **A cause with no pin stops the build,** even behind a guarantee that is
  already accepted. When a dependency's update gives up through a new chain, the
  build names it, marked new, until it is accepted again.
- **A pin with no cause is a warning.** The entry accepts more than the protocol
  gives up now, so nothing more is given up; the warning names the chain, and
  `comline deps accept` trims it.
- **More than 256 chains for a protocol is refused,** all its guarantees counted
  together, in the dependency's own build and in yours. The way out is to bound
  the shared type or the field that holds it (give it a maximum), so that fewer
  paths reach a cause; a marker removes no chain. An entry that pins more than
  256 is an error.
- **A dependency whose source the build can't see fails closed.** With no
  chains to compare, what it gives up counts as given up and can't be accepted,
  and so does any part of its chains that can't be seen.
- **The older set form is still read.** `Orders = ["bounded_size"]` accepts the
  protocol for exactly that set, and pins nothing. `comline deps accept` on that
  protocol rewrites it as pins; entries for other protocols are left as written.

## What's frozen, and what changes the version

`comline package build` lowers the manifest to IR units and stores them with every
version, so a version carries its own declarations. A change to the manifest
counts like a schema change; the rules are in
[Manifest changes](../versioning.md#manifest-configidp-changes).

It never holds an output path: where generated code lands is the consumer's
choice, in [`comline.toml`](user-configuration.md).
