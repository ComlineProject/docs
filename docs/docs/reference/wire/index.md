# Wire

Everything two peers have to agree on for their bytes to make sense to each
other is the **wire**. It has four layers, from the values out:

| Layer | Does | Official ones | Chosen by |
| --- | --- | --- | --- |
| [**Format**](formats/index.md) | turns values into bytes | `comline.packed@1` (the default), `json@1`, `msgpack@1` | `wire.format` in `config.idp` |
| [**Envelope**](envelopes/index.md) | wraps a call or a reply around those bytes, with what the other end needs to route it | `comline.call@3` (the default), `comline.call@2`, `comline.call@1`, `jsonrpc@1` | a protocol's `@envelope`, else `wire.envelope` |
| [**Handshake**](handshakes/index.md) | runs once when a connection opens, before the first call, to check both ends agree | `comline.handshake@2` (the default), `comline.handshake@1`, `none` | a protocol's `@handshake`, else `wire.handshake` |
| [**Transport**](transports/index.md) | carries the frames, and on a byte stream delimits them with a length prefix (stream framing) | TCP and in-memory | your code, when you connect |

The first three are named, versioned and profiled, because both ends have to
agree on them: they're declared in a package's `config.idp`, the official ones
by a package built into the toolchain
([Official wire profiles](official-wire-profiles.md)), a third party's under
`wire.declares` ([Wire](../../developer/extending/wire.md)). A transport
doesn't change the bytes of a call, so it's plain code in your program. Its
only part of the bytes is the stream prefix, specified with the conformance
cases ([Stream framing](../conformance/wire.md#stream-framing)).
What each kind of transport means for Comline's features, from loss to calls
in both directions, is in [Transports](transports/index.md).

Comline's own designs are named `comline.<what>@N`. Names of external
standards stay bare (`json@1`, `msgpack@1`, `jsonrpc@1`), and a third party's
take a reverse-domain name, such as `com.acme.lines@1`.

How the layers fit together, from a call to its frame, is in
[Call systems & serialization](../../guides/runtime/call-system.md).
