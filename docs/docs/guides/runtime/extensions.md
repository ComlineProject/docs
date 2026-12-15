# Extensions

A connection's **extensions** hold typed values that belong to that
connection: what the application knows about the peer, such as who logged in
or the address it dialled from, and what it keeps for the peer, such as a
rate-limit bucket. Every handler for a call on the connection can read and
change them. They work like `http::Extensions` in Rust or a request context in
other frameworks, but they last as long as the connection rather than one
call.

Extensions are a runtime concept. The schema says nothing about them, the
wire never carries them, and the peer can't see them.

## The model

- **One value per type.** The type is the key: storing a value replaces the
  one of the same type, and reading names the type to read. Give each piece of
  data its own type (`PeerAddr`, `Session`), not a bare string or address, so
  two parts of the application can't overwrite each other's values by accident.
- **Owned by one connection.** Each connection starts with empty extensions,
  and they are dropped when it closes. Two connections never share a value
  unless you store the same shared object in both.
- **Reached through the peer.** On a [connection](call-system.md#connections),
  every handler gets the peer that made the call as its first argument, and
  that peer has the connection's extensions. Code holding the connection
  itself reaches the same extensions.
- **Local only.** Nothing in extensions is sent. To tell the peer
  something, put it in the protocol.
- **Allocated when stored.** Storing a value allocates; reading one doesn't.
  The [Rust](../../languages/rust/extensions.md#what-it-allocates) page lists
  each allocation, for targets that count them.

## Who writes them

| Writer | When | Typical values |
|---|---|---|
| The accepting or dialling code | After the handshake, before the connection serves | What the transport knows: peer address, TLS identity, the listener it came in on |
| Handlers | During a call | A session after a `login` call, per-peer counters, a rate-limit bucket |
| Generated code | During `accept` and `connect` | What a [`comline.handshake@2`](../../reference/wire/handshakes/comline.handshake@2.md) handshake agreed, which generated senders check before they call |

The generated value has a type of the generated code's own, so it can't
collide with yours. Read it through the package's `negotiated` and `warnings`
functions, not directly.

## Seeding a connection

The runtime doesn't record where a connection came from. A transport moves
frames, not addresses, and an in-memory transport has no address at all. The
code that accepted the socket does know, so it stores what handlers need:

1. Accept the socket, and keep what it tells you (its peer address, say).
2. Open the connection with the package's `accept` (or `connect`), not
   `serve`. `serve` keeps the connection to itself until the peer leaves.
3. Store the values in the connection's extensions.
4. Run the connection.

A value stored before the connection serves is there for the first call. The
language guides say when that is, as it differs by runtime.

!!! note "Behind a proxy"
    The socket's address is the last hop's. Behind a load balancer or reverse
    proxy, that is the proxy. Comline carries no forwarded-for header, so if
    handlers need the original client's address, send it in the protocol or
    have the proxy pass it on in a way your transport can read.

## Lockstep servers

A lockstep client and server (`comline.call@1`) has no
[connection](call-system.md#connections), so it has no extensions, and its
handlers don't get a peer. It doesn't need them. Extensions exist because a
connection's handlers serve whichever peer called. A lockstep server serves
one transport, so it has one peer, and the provider made for that transport
does the job of extensions:

- **Make a provider per transport,** and give it what you know about the
  peer (its address, say) when you make it.
- **Keep per-peer state in its fields.** Values that change during calls
  live there too.

A handler written for a connection reads the peer's extensions, so moving it
to lockstep means reading the provider's fields instead. If handlers need
per-peer context and should work the same on both, use a connection. It is
the default, and `comline.call@1` is the opt-out for plain request and reply.

## Per language

- [Rust](../../languages/rust/extensions.md)
- [TypeScript](../../languages/typescript/extensions.md)
