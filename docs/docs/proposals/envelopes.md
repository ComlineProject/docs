# Envelopes

Status: **accepted** 2026-12-07, not implemented · Renames framings, the
`datagram` family, the `comline` handshakes and `packed` · Relates to [Transports](transports.md),
[Packet dispatch](packet-dispatch/index.md) and
[`datagram@4`](dependency-protocols/comline.call@4.md)

**The question:** Comline calls the layer that wraps a call in a frame a
**framing**. Everywhere else, framing means splitting a byte stream into
messages, which in Comline is the transport's job (the `u32` length prefix).
And the official family, `datagram@N`, suggests UDP, though it runs over any
transport and by default over TCP. And while renaming, should Comline's own
encodings share one naming rule?

Where things stand:

- **The layer is named in everything a user writes:** the `wire = { framing }`
  key, the `@framing` annotation, `settings.annotations.framing`,
  `kind = "framing"` in encoding declarations, and the `framings = { … }`
  block that packet dispatch decided on but hasn't built.
- **And in what they read:** `comline inspect`, diagnostic codes
  (`validation::reverse-calls-need-framing`,
  `validation::format-doesnt-fit-framing`), `RuntimeError::Framing`, the C ABI's
  `COMLINE_ERR_FRAMING` and `COMLINE_ERR_UNKNOWN_FRAMING`, and the conformance
  profiles and vectors.
- **Stream delimiting is also called framing**, in the conformance reference's
  [stream framing](../reference/conformance/wire.md#stream-framing).
- **`datagram@1` to `@3` are built**, with `datagram` accepted as a spelling
  of `@1`. `datagram@4` is accepted but not built, and `comline.packet@1` is a
  draft.
- **The handshakes are `comline@1` and `comline@2`**: the project's name
  used as the encoding's name, unlike `comline.packet@1`.
- **The default format is `packed@1`**, Comline's own design, though its name
  is bare like the external `json@1` and `msgpack@1`.
- **"Envelope" today names part of a reply:** the outcome byte (`00` ok, `01`
  error, `02` fault) and what follows.
- **"Call system"** names the whole stack (format, framing, handshake and
  transport) in [Call systems & serialization](../guides/runtime/call-system.md).

## Decision

### The names

| Today | Becomes |
|---|---|
| framing, the layer | **envelope** |
| `wire = { framing = … }`, `@framing`, `settings.annotations.framing` | `wire = { envelope = … }`, `@envelope`, `settings.annotations.envelope` |
| `kind = "framing"`, a profile's kind | `kind = "envelope"` |
| `framings = { … }` (packet dispatch, not built) | `wire = { envelopes = { … } }` |
| `datagram@1` (and the bare `datagram`) | **`comline.call@1`** |
| `datagram@2` | **`comline.call@2`** |
| `datagram@3` | **`comline.call@3`** |
| `datagram@4` (accepted, not built) | **`comline.call@4`** |
| `comline.packet@1` (draft) | unchanged |
| `comline@1`, `comline@2` (handshakes) | **`comline.handshake@1`**, **`comline.handshake@2`** |
| `none` (no handshake) | unchanged, it isn't declared |
| `packed@1` (the default format) | **`comline.packed@1`** |
| `jsonrpc@1` | unchanged, it names an external standard |
| a reply's envelope (`00`, `01`, `02` and what follows) | **outcome** |
| stream framing (the `u32` prefix) | unchanged: framing now means only this, and it belongs to the transport |
| call system | unchanged, the whole stack |

The version numbers carry over, so every existing reference maps one to one
and the history still reads in order: `comline.call@1` is lockstep,
`comline.call@2` calls by position, `comline.call@3` by wire number.

**The rule:** Comline's own designs are named `comline.<what>@N`, as
`comline.packet@1` already is: `comline.packed`, `comline.call`,
`comline.packet` and `comline.handshake`. Names of external standards stay bare (`json@1`,
`msgpack@1`, `jsonrpc@1`). A third-party encoding keeps its reverse-domain
name, as in `com.acme.lines@1`.

### The umbrella: wire

The docs called formats, envelopes and handshakes together **encodings**.
Elsewhere "encoding" means only how data becomes bytes: ASN.1's encoding rules
(X.690), XDR (RFC 4506), SOAP Encoding beside the SOAP envelope. No standard
has one word for all three, so Comline uses **wire**, as the `wire` key and
the Wire reference section already do.

| Today | Becomes |
|---|---|
| encodings, the umbrella | **wire** |
| [Official encodings](../reference/wire/official-wire-profiles.md) | Official wire profiles |
| [Extending → Encodings](../developer/extending/wire.md) | Extending → Wire |
| the official encodings package | the official wire package |
| `EncodingKind` | `WireKind` |
| the guarantees encoding agreement and encoding conformance | wire agreement and wire conformance |
| `unverified::encoding-agreement`, `unverified::encoding-conformance` | `unverified::wire-agreement`, `unverified::wire-conformance` |
| `connection::encoding-mismatch` | `connection::wire-mismatch` |

Format stays "format": it's the one place "encoding" was right.

### Configuration under `wire`

With "wire" as the umbrella, everything about it moves under the `wire` key in
`config.idp`, so no noun is needed for "one format, envelope or handshake".
Today the handshake is a separate key beside `wire`, and a package declares its
own under `encodings`:

```idp
wire = { format = "json@1" framing = "datagram@3" }
handshake = { name = "comline@2" scope = "package" }
encodings = {
    "com.acme.lines@1" = { kind = "framing" profile = "profiles/lines.json" }
}
```

After:

```idp
wire = {
    format = "json@1"
    envelope = "comline.call@3"
    handshake = { name = "comline.handshake@2" scope = "package" }
    declares = {
        "com.acme.lines@1" = { kind = "envelope" profile = "profiles/lines.json" }
    }
}
```

- **The handshake keeps its table**, with `name` and its options (`scope`,
  `newer_consumer`, `exchange`), only inside `wire`.
- **Per protocol** the same: `protocols = { admin = { wire = { envelope = …,
  handshake = { … } } } }`. The `@envelope` and `@handshake` annotations stay
  annotations.
- **Packet dispatch's named instances** (`framings = { … }`, not built) become
  `wire = { envelopes = { … } }`.

| Diagnostic today | Becomes |
|---|---|
| `config::encoding` | `config::wire-declaration` |
| `config::encoding-name` | `config::wire-declaration-name` |
| `config::encoding-profile` | `config::wire-declaration-profile` |
| `connection::unsupported-encoding` | `connection::unsupported-wire` |

### The vocabulary after

- A **format** turns values into bytes.
- An **envelope** wraps a call or a packet, and a reply's outcome, into a
  **frame**: which protocol, which function or packet, which request.
- A **handshake** is the first frames on a connection.
- A **transport** carries whole frames. A byte stream has no boundaries, so a
  stream transport **frames** them with a `u32` length prefix.

### No deprecation

Every old name is replaced outright, used or not. There are no aliases, the old
spellings aren't accepted, and no page keeps them except to record the change.
This is allowed in [early days](../conduct/phases.md). An old name is refused like any
unknown name, without a hint pointing to the new one: before 1.0, Comline
doesn't carry that support.

### What it changes on the wire

- **The frames themselves don't change.** `comline.call@3` is byte for
  byte `datagram@3`, and so on for each version.
- **The handshake does.** `comline@1` sends the framing's name hash, and
  `comline@2`'s parameter hashes cover each encoding's name, the handshake's
  own included. A peer built before the rename
  refuses one built after, even with identical frames. The kind byte in
  `comline@2` (`01`) is unchanged; it only gets the new name.
- **A package's first build after the rename is a wire change**, and its next
  release a breaking one, as when `datagram@3` became the default.
- **The frozen IR records the names**, so core's IR format stamp moves with
  the rename.

## Rollout

In dependency order. Each repo is renamed in one PR, without a transition
period.

1. **runtime**:
   - the conformance spec: `profiles/comline.call@N.json`, `vectors/envelope-call*.json`
     and `envelope-jsonrpc.json`, and the `"framing"` field in conformance
     requests, which becomes `"envelope"`;
   - the Rust types (`Framing`, `Datagram3Framing`, `RuntimeError::Framing`
     and the rest);
   - the C ABI's error codes, which are still 0.x;
   - the format's profile `profiles/comline.packed@1.json` (its vectors,
     `format-packed` and `sizes-packed`, keep their names);
   - the handshake types and identifiers (`Comline2Config`, `comline2_answer`
     and the rest), and the conformance case kinds named after them, such as
     `comline2_negotiate`;
   - the fuzz targets and benches.
2. **core**:
   - the official encodings and the configuration keys, including
     everything moving under `wire` (below);
   - the annotation and settings;
   - `EncodingKind`;
   - the diagnostic codes, which become `validation::reverse-calls-need-envelope`
     and `validation::format-doesnt-fit-envelope`;
   - the IR format stamp.
3. **The core pin cascade**: generation, comline-rust and comline-typescript
   (both runtimes and the vendored vectors), cli (`inspect` output),
   language-server (completion and hover), and playground. Then simulator,
   formatter, specification, examples and the VS Code extension.
4. **docs**:
   - `reference/wire/framings/` moves to `reference/wire/envelopes/`, the
     handshake pages to `comline.handshake@N` and the format page to
     `comline.packed@1`, without redirects, as the docs rework did;
   - each language's "Framing & wire format" page becomes **Envelope &
     format** (`languages/<lang>/envelope-and-format.md`), keeping one
     section for each, as XDR and the RPC message are kept apart in ONC RPC;
   - every proposal that names the old terms is updated;
   - the wire index explains the four layers;
   - a Transports reference page uses "framing" only in the stream sense.

About 3,500 mentions of `framing`, 1,500 of `datagram`, 1,100 of
`comline@1`/`@2` and 1,100 of `packed@1` across the repos,
most of them in runtime, core, docs and specification. The work is mechanical.

## Alternatives considered

| For the layer | Why not |
|---|---|
| call system | already names the whole stack, and packets aren't calls |
| exchange | the handshake docs use it as a verb; in AMQP it means a router |
| addressing | doesn't cover the reply's outcome, and suggests network addresses |
| calling convention | precise for calls, but doesn't fit packets |
| messaging | every layer carries messages |
| courier | a metaphor that needs explaining, and suggests a transport |
| binding, dispatch, header, protocol | each already means something else here |

| For the family | Why not |
|---|---|
| bare `call@N` | the `comline.` prefix marks Comline's own designs, as `comline.packet@1` does |
| `rpc@N` | awkward beside `jsonrpc@1` |
| `request@N` | replies are half of what it carries |
| `native@N` | says nothing about what it does |
| new names, with the old kept as aliases | the old names would stay in the handshake for good |
| restarting at `comline.call@1` for today's `datagram@3` | breaks the one-to-one mapping and reorders history |
