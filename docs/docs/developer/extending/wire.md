# Wire

The **wire** is everything two peers have to agree on for their bytes to make
sense to each other. It has three kinds of entry, and each has its own page:

| Kind | Does | Official ones | Page |
| --- | --- | --- | --- |
| **format** | turns values into bytes | `comline.packed@1`, `json@1`, `msgpack@1` | [Formats](formats.md) |
| **envelope** | wraps a call or a reply around those bytes | `comline.call@3`, `comline.call@2`, `jsonrpc@1` | [Envelopes](envelopes.md) |
| **handshake** | runs once when a connection opens, before the first call | `comline.handshake@1`, `comline.handshake@2` | [Handshakes](handshakes.md) |

All three go the same way, and this page covers that shared path: declare it,
profile it, prove it, use it, map it. The kind's own page covers its facts,
its vectors and the type to implement.

```mermaid
flowchart LR
    D["1. declare<br/>config.idp wire.declares"] --> P["2. profile<br/>its facts"]
    P --> V["3. vectors<br/>prove an implementation"]
    D --> U["4. use<br/>wire, @envelope"]
    U --> M["5. map<br/>a type per language"]
    M --> G["generated code<br/>names that type"]
```

## 1. Declare it

A package declares the wire entries it defines under `wire.declares` in
`config.idp`:

```idp title="config.idp"
congregation acme_lines
specification_version = 1

wire = {
    declares = {
        "com.acme.lines@1" = {
            kind = "envelope"
            profile = "profiles/lines.json"
            map = {
                rust = { type = "acme_lines::LinesEnvelope" package = "acme-lines" version = "0.1" }
                typescript = { type = "LinesEnvelope" package = "@acme/lines" version = "^0.1.0" }
            }
        }
    }
}
```

| Key | Meaning |
| --- | --- |
| name (the entry's key) | `<namespaced name>@<n>`, such as `com.acme.lines@1`. Required. |
| `kind` | `"format"`, `"envelope"` or `"handshake"`. Required. |
| `profile` | Path to the profile file, relative to the package, with no `..`. Required. |
| `map` | Optional. Per language, a suggested implementation: `type` (required), `package` and `version` (both optional). |

`comline package build` checks the entry:

- the name is namespaced, has a version, and isn't declared twice;
- no other key is allowed, and `map` entries allow only `type`, `package` and
  `version`;
- the profile is readable, parses, is of the same `kind`, and is named for the
  same entry;
- the profile states exactly the facts its kind needs, each with a value that
  fact may take;
- the [vectors file](#3-writing-vectors), if there is one, has every case the
  profile names, and none for another entry.

The entry is frozen with the profile's hash, so a published version carries
what it declared.

## 2. Write the profile

A profile is a JSON file of **facts**: how the format, envelope or handshake
behaves where it matters to compatibility. Each fact has a value and names the vector cases that
prove it.

```json title="com.acme.lines@1.json"
{
  "name": "com.acme.lines@1",
  "kind": "envelope",
  "facts": {
    "calls": { "value": "by_name", "proven_by": ["lines/request"] },
    "directions": {
      "value": "both",
      "proven_by": ["lines/request", "lines/ok", "lines/reject-ok-as-request", "lines/reject-request-as-ok"]
    },
    "errors": { "value": "by_ordinal", "proven_by": ["lines/error"] },
    "payload": { "value": "opaque", "proven_by": ["lines/request-params-msgpack"] },
    "protocol": { "value": "unnamed", "proven_by": ["lines/request"] }
  }
}
```

The facts are fixed per kind, and each kind's page lists them with what they
mean: [format](formats.md#its-profile), [envelope](envelopes.md#its-profile),
[handshake](handshakes.md#giving-up-guarantees). A format or envelope profile
must state all of its kind's facts. A handshake profile may leave any fact
out: an agreement then reads as `false`, and `schema_comparison` as
`whole_schema`.

A profile is fixed for its version: changing a fact means a new `@n`. The
[version comparison](../../reference/versioning.md#rules-that-depend-on-the-wire)
reads only the official profiles for now, so yours counts as the strictest
there, whatever it states.
For the official profiles, see the
[specification's `profiles/`](https://github.com/ComlineProject/specification/tree/main/profiles).

## 3. Writing vectors

**Vectors** are byte-exact cases that prove an implementation. They sit beside the profile: the profile's
path with `.json` replaced by `.vectors.json`, so `profiles/lines.json` has
`profiles/lines.vectors.json`.

```json
{
  "feature": "lines",
  "cases": [
    {
      "id": "lines/error",
      "op": "response",
      "input": { "envelope": "com.acme.lines@1", "kind": "err",
                 "request_id": "7", "id": 2, "body": "6e6f" },
      "bytes": "455252203720322036653666"
    },
    {
      "id": "lines/reject-unknown-kind",
      "op": "response",
      "input": { "envelope": "com.acme.lines@1" },
      "bytes": "4d415942452039",
      "expect": "reject"
    }
  ]
}
```

- Each kind proves itself with its own ops: a format with `encode` and
  `decode` ([Formats](formats.md#its-vectors)), an envelope with `request` and
  `response` ([Envelopes](envelopes.md#its-vectors)), a handshake with
  `handshake_check` ([Handshakes](handshakes.md#giving-up-guarantees)).
- `bytes` is lowercase hex. 64-bit integers are decimal strings.
- `"expect": "reject"` says the bytes must be refused.
- Every `proven_by` entry in the profile names a case in this file. The file
  above is cut short: of the cases that profile names, it has `lines/error`.

`comline package build` refuses a vectors file that couldn't prove the profile
beside it: one with no cases, without a case the profile names, or with a case
for another wire entry. It runs no implementation, so a file it takes says what
an implementation has to do, and not that one does it. Only running it shows
that.

The case format is a public, versioned spec: see the
[conformance reference](../../reference/conformance/wire.md) for the ops, the value
encoding and the rules a case is judged by.

To run it, write a small program that speaks the **ops protocol**: one JSON
request per line on stdin, one reply line each on stdout, exit 0 when stdin
ends. Its `version` reply lists the wire entries it implements. Then:

```sh
comline conformance --impl ./target/release/acme-lines-conformance
```

The report gives, per wire entry, how many cases pass, whether each profile fact
is **proven** (every case it names passes and shows its value), and a byte diff
for each failed encode. A failed or unimplemented case, or an unproven fact,
exits with `1`. The flags, limits and report are in the
[CLI reference](../../reference/tools/cli/index.md#commands).

- `comline conformance` runs every wire entry the package declares. An entry
  with no vectors file is an error, so name the ones you mean with
  `--wire`.
- The official wire profiles are proven by the specification's corpus. Run them
  with `--corpus <dir>`, where `<dir>` is a checkout of the
  [specification](https://github.com/ComlineProject/specification).

### Shipping no vectors

Vectors are optional, but leaving them out is recorded. A namespaced format or
envelope whose package ships no `profiles/x.vectors.json` beside its profile
`profiles/x.json` **gives up wire conformance**: nothing proves that an
implementation encodes what the name promises. The official wire profiles
never give it up.

The usual [@unverified rules](../../guides/idl/protocol.md#giving-up-a-guarantee)
apply to any protocol that uses it, through `wire.format`, `wire.envelope` or
`@envelope`, and the defaults `comline.packed@1` and `comline.call@3` are official so they
don't. A missing marker is a build error, a needless one is a warning, and a
consumer accepts the set with `accept_unverified`. The diagnostic names the
cause:

```text
gives up wire conformance (envelope `com.acme.lines@1` ships no conformance vectors)
```

Adding the vectors file restores the guarantee, and the marker is then
needless. No run of an implementation is asked for or recorded: whether yours
passes is for you to check, with `comline conformance` in your CI.

## 4. Use it in a schema

Once a package declares a wire entry, it, or a package that depends on it,
can name it:

```idp
wire = { format = "com.acme.codec@1" envelope = "com.acme.lines@1" }
```

```ids
@envelope = "com.acme.lines@1"
protocol Billing { /* ... */ }
```

A namespaced name that nothing declares is a build error: *"envelope
`com.acme.lines@1` isn't declared: declare it under `wire.declares` in this
package's config.idp, or depend on a package that does"*. It is never quietly
replaced by a default.

Each kind's page has its own rules for where it can be named:
[formats](formats.md#declare-and-use-one),
[envelopes](envelopes.md#declare-and-use-one),
[handshakes](handshakes.md#declare-and-use-one).

## 5. Map it to a type

Generated code has to name a type that implements the wire entry in each
target language. The mapping comes from two places, and the first one that answers
wins:

1. **The consumer's override**, in `comline.toml`.
2. **The declaring package's `map`** for that language.

If neither answers for a wire entry the package uses, `comline generation`
fails with one sentence per entry:

```text
wire entry `com.acme.lines@1` has no rust mapping: map it in comline.toml, under `[generate]`
or the target, as `wire = { "com.acme.lines@1" = "<type>" }` ...
```

The override is a table in `comline.toml`, on `[generate]` for every target or
on one `[[generate.target]]`:

```toml
[generate]
wire = { "com.acme.lines@1" = "acme_lines::LinesEnvelope" }

[[generate.target]]
language = "rust"
wire     = { "com.acme.lines@1" = { type = "acme_lines::LinesEnvelope", package = "acme-lines", version = "0.1" } }
```

A value is the type alone, or a table of `type`, `package` and `version`. A
target's entry beats `[generate]`'s, name by name. An official entry may be
written in any spelling (`jsonrpc@1` and `json-rpc` are one entry).

What the generated code does with the type:

- **Rust:** an envelope or handshake type is written as a bare path, such as
  `acme_lines::LinesEnvelope`, so it needs to be a unit struct (or constant). A
  format type is built with `Type::default()`.
- **TypeScript:** the type is a class, built with `new LinesEnvelope()`, and is
  imported from `package` when one is given. A mapping with no `package`
  assumes the class is already in scope.
- **`lib` mode** adds `package` to the generated `Cargo.toml` or
  `package.json`, at `version` (`*` if there is none), when
  the generated code names a type from it. The official runtime package is
  already a dependency. **`code` mode** has no manifest to edit, so adding the
  dependency is yours to do.

The type has to implement the kind's trait in the runtime:
[`WireFormat` or `Codec`](formats.md#implementing-it) for a format,
[`Envelope`](envelopes.md#implementing-it) for an envelope,
[`Handshake`](handshakes.md#implementing-a-handshake) for a handshake.

## Becoming official

A third-party wire entry becomes official by contributing its profile, vectors
and implementations to the official packages. It keeps its namespaced name,
because renaming it would change the handshake and break existing peers.
