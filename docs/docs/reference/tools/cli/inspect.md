# comline inspect

```
comline inspect [--json]
```

`comline inspect` shows what each protocol speaks on the wire and which
[guarantees](../../../guides/idl/protocol.md#giving-up-a-guarantee) it keeps. Like
`comline package check`, it compiles the package and writes nothing to `.comline/`.

It reads the latest build's facts from `.comline/`, so it first checks the
store's [IR format stamp](../../../guides/ir/cas.md#the-ir-format-stamp). A store
written in another IR format is refused, exiting `2`, with a hint to run
`comline store migrate` or `comline store reset`. A project never built
has no store to check, and shows no facts.

## What it shows

For each protocol, the package's own and then its dependencies':

- **The choices:** the format, envelope and handshake it resolves to, their
  parameters, and where each came from.
- **The guarantees:** schema agreement, wire agreement, wire
  conformance, version honesty and bounded size. Each one is held or given up. A given-up
  one shows the cause and whether it's been accepted. The protocol's
  `@waives` reason is shown with its choices.
- **The compatibility facts**, for your own protocols, once the package has
  been built: its path, line, shape hash and each function's since, as the
  latest build records them, keyed by `namespace::Protocol` ([Compatibility facts](../../versioning.md#compatibility-facts)).
  They're of the latest build, not of unbuilt edits.

### Where a choice comes from

| Shown as | JSON `source` | Meaning |
|---|---|---|
| `from @envelope`, `from @handshake` | `annotation` | The protocol's own annotation. |
| `from config.idp ...` | `package_default` | The package's `wire.format`, `wire.envelope` or `wire.handshake` ([Wire defaults](../../../guides/packages/index.md#wire-defaults)). |
| `core's default` | `core_default` | Nothing named one, so core's default applies: `comline.packed@1`, `comline.call@3`, `comline.handshake@2` (`comline.handshake@1` in a package whose protocols aren't all on `comline.call@3`). |
| `JSON-RPC's format` | `envelope` | The envelope is JSON-RPC and the package names no format, so the format is JSON. |

A dependency's protocol shows its own package's defaults, not yours.

### Why a guarantee is given up

The causes are core's, the same ones `comline package check` reports:

- `handshake `none``: no handshake, so neither agreement is checked.
- `handshake `<name>` doesn't establish it`: the handshake's profile doesn't
  state that guarantee.
- `envelope `<name>` ships no conformance vectors` (or `format`): nothing proves
  an implementation encodes what the name promises.
- `a string, list or nesting it reaches has no maximum`: the protocol gave up
  `bounded_size` ([maxima](../../../guides/idl/types.md#every-string-and-list-has-a-maximum)).

What the official wire profiles state and establish is listed in
[Official wire profiles](../../wire/official-wire-profiles.md).

### Who has accepted it

A consumer accepts what a dependency's `@waives` protocol gives up under
that dependency in its own `config.idp` (`accept_waivers`). So:

- For a **dependency's** protocol, you're the consumer. It shows
  `accepted by <your package>`, or `not accepted`, which `comline package check`
  refuses.
- For your **own** protocols, the consumers are other packages, which this
  one can't see. It shows that acceptance is up to each consumer.

## Example

```
$ comline --plain inspect
protocol api::Orders (shop)
  format     comline.packed@1         core's default
  envelope   comline.call@1           from config.idp `wire.envelope`
  handshake  comline.handshake@1      core's default

  schema agreement       held
  wire agreement         held
  wire conformance       held
  version honesty        held
  bounded size           held

  api::Orders as of build 0.2.0-dev.1
  line       0.2.0
  shape      5a13d1c49ddfb76184bfe703563fa91bd772175ee15baf65244bf4f16be339cd
  since      place                    0.1.0
  since      cancel                   0.1.0
  since      track                    0.2.0

protocol api::Legacy (shop)
  format     json@1                   JSON-RPC's format
  envelope   jsonrpc@1 (method_names = qualified) from @envelope
  handshake  none                     from @handshake
  waiver     "the 2009 gateway can't run a handshake"

  schema agreement       given up
      because handshake `none`
      through 1 chain:
          `shop`: acknowledged by protocol `Legacy`: "the 2009 gateway can't run
              a handshake"
          ends at: the protocol's `@handshake = "none"`
      acceptance: up to each consumer's config.idp
  wire agreement         given up
      because handshake `none`
      through 1 chain:
          `shop`: acknowledged by protocol `Legacy`: "the 2009 gateway can't run
              a handshake"
          ends at: the protocol's `@handshake = "none"`
      acceptance: up to each consumer's config.idp
  wire conformance       held
  version honesty        held
  bounded size           held
```

The report goes to stdout. Without `--plain`, held and given-up rows are
marked and coloured.

## JSON

`--json` prints the same as `{ "protocols": [...], "facts": {...} }`. Each
protocol looks like this:

```json
{
  "package": "shop",
  "dependency": false,
  "schema": "api",
  "name": "Legacy",
  "format": { "value": "json@1", "params": {}, "source": "envelope" },
  "envelope": { "value": "jsonrpc@1", "params": { "method_names": "qualified" }, "source": "annotation" },
  "handshake": { "value": "none", "params": {}, "source": "annotation" },
  "waives": true,
  "guarantees": [
    {
      "guarantee": "schema_agreement",
      "held": false,
      "causes": ["handshake `none`"],
      "reason": "the 2009 gateway can't run a handshake",
      "acceptance": { "state": "unknown" }
    },
    ...
  ]
}
```

`acceptance` is `{ "state": "not_needed" }` for a held guarantee, `unknown`
for your own protocol's, `not_accepted`, or
`{ "state": "accepted", "by": "<package>" }`.

`facts` is the latest build's compatibility facts, or `null` before the first
build:

```json
{
  "id": "3f2a9c41d07e4b1c8a65f2e0d91b7c34",
  "version": "0.2.1-dev.1",
  "protocols": [
    {
      "path": "api::Orders",
      "namespace": "api",
      "name": "Orders",
      "line": "0.2.0",
      "number": 0,
      "identity": "c81f0e6b…",
      "shape_hash": "5a13d1c4…",
      "functions": [
        { "name": "place", "since": "0.1.0", "number": 0, "identity": "07be42d9…" },
        { "name": "cancel", "since": "0.1.0", "number": 1, "identity": "e25c7a10…" },
        { "name": "track", "since": "0.2.0", "number": 2, "identity": "9d3f6b84…" }
      ],
      "additions": [
        {
          "path": "api::Status",
          "place": "41b80e7d…",
          "functions": [2],
          "added": [{ "name": "Returned", "number": 3, "identity": "d6027fa9…" }]
        }
      ]
    }
  ],
  "wire_entries": [
    { "kind": "format", "name": "comline.packed@1", "params": {}, "param_hash": "…" },
    ...
  ]
}
```

## In the editor

Hovering a protocol's name, its `@envelope` or its `@handshake` in VS Code
shows the same summary as tables. The language server compiles the package
from disk for it, so it reflects the last save.

## Not shown

A dependency's compatibility facts aren't shown: they belong to its own
package. Comparing the facts of two packages or versions is left to
`comline store diff` and to the handshake
([runtime#15](https://github.com/ComlineProject/runtime/issues/15)).
