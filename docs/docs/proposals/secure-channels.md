# Secure channels

Status: **accepted** (2026-12-17) · tracked in
[runtime#148](https://github.com/ComlineProject/runtime/issues/148) · only the
[framing](#framing-over-any-byte-stream) is built · Builds on
[Connections](connections.md), [Transports](transports.md),
[IPC](ipc.md#who-the-peer-is) and
[Extending the call system](extensibility.md#transports-and-dispatchers)

**The question:** Comline has no TLS, and nothing else that protects what a
connection carries. Where does encryption go, how does a handler learn who the
peer is, and how does an application refuse to run over a channel that isn't
secure? That includes connections that pass through a relay, which must not see
what they forward.

## Where things stand

- **Nothing is encrypted.** The runtime frames any byte stream
  ([below](#framing-over-any-byte-stream)), so a user can bring a TLS one, but it
  ships no TLS.
- **Handlers can't see who the peer is.** A connection has
  [`Extensions`](connections.md#per-connection-state-and-interceptors) for typed
  per-connection data. The Connections proposal names "TLS identity" as
  something the transport should put there, but no transport reports anything.
- **The IPC draft has the same need for local peers.** The OS reports a local
  peer's process, user and group (`SO_PEERCRED` and the like), which
  [IPC](ipc.md#who-the-peer-is) puts in the connection's state.
- **Transports stay out of the handshake.** They don't change the bytes a format
  or envelope produce, so they need no name, profile or declaration
  ([decided 2026-10-31](extensibility.md#transports-and-dispatchers)).

## Two layers, two answers

"Something that transforms the data before it's decoded" covers two different
layers:

```text
format → envelope → [frame transforms] → framing (u32 prefix) → [stream security] → socket
```

| | Stream security | Frame transforms |
|---|---|---|
| **Examples** | TLS; Noise sealing over frames ([below](#sealing-through-relays-comlinesealed1)) | compression |
| **What it changes** | a byte stream or frame channel into another one | one frame into another, after the envelope |
| **Who agrees on it** | its own handshake, before Comline's | nothing outside Comline, so `comline.handshake@2` has to |
| **Seen by the Comline handshake** | no: it runs underneath, as a transport | yes: it's a wire choice like format and envelope |

**This page covers stream security.** Frame transforms are
[a separate proposal](#split-out-of-this-page).

Encryption is always stream security, even end-to-end encryption through a
relay. If the peers agreed on encryption in the Comline handshake, that
handshake would run in the clear, and a relay would read every schema hash,
package fact and protocol name in it.

## TLS under the transport

### Framing over any byte stream

**Built 2027-01-03** in
[runtime#270](https://github.com/ComlineProject/runtime/pull/270). `Framed<S>` frames any
stream: `S: ByteStream` blocking, `S: AsyncRead + AsyncWrite` with tokio. `Tcp` stays as
the name for framing over a `TcpStream`.

Any stream then works without a new transport: a Unix socket today, and
`rustls::StreamOwned` and `tokio_rustls::TlsStream` with the `tls` feature
([runtime#151](https://github.com/ComlineProject/runtime/issues/151)). `no_std` is left
out: `std::io`'s `Read` and `Write` don't exist there.

**Timeouts are a capability of the stream.** `ByteStream` is `Read + Write` with a read
timeout, a write timeout and a way to end the stream
([its methods](../developer/extending/transports.md#over-a-byte-stream)). The runtime
implements it for `TcpStream` and `UnixStream`. A stream without timeouts is wrapped in
`NoTimeouts`, so nobody loses them by accident.

### TLS itself

- **Comline doesn't implement TLS.** A `tls` feature (rustls) adds `connect` and
  `accept` helpers. Certificate policy stays in the user's rustls
  `ClientConfig` / `ServerConfig`: Comline never decides which roots, names or
  client certificates to trust.
- **The TLS handshake has a deadline.** rustls's `StreamOwned` runs its
  handshake lazily, on the first read or write. A blocking connection's first
  write, the Comline hello, would then wait on the TLS handshake with no read
  timeout set, and could hang. The helpers finish the TLS handshake themselves,
  within a timeout they take (by default 10 s, the runtime's
  `DEFAULT_HANDSHAKE_TIMEOUT`), before returning a transport. A lazily handshaking stream a user frames directly is
  documented as able to block on its first send.
- **No STARTTLS.** The Comline handshake never upgrades a plain connection to
  TLS. An in-band upgrade can be stripped by anyone on the path. A connection is
  TLS from its first byte, or not at all.
- **Other languages use their own TLS.** Transports are runtime code per
  language, so each runtime uses its platform's TLS (Node's `tls`, `wss://` in a
  browser). Nothing on the wire changes.
- **QUIC fits the same way.** It brings TLS 1.3 and message streams of its own,
  so a QUIC transport implements `Transport` / `AsyncTransport` and nothing above
  it changes.

## Sealing through relays: `comline.sealed@1`

Some connections pass through something that forwards frames:

- a gateway;
- a rendezvous for peers behind NAT;
- a broker relaying calls between two peers.

TLS to the relay protects only the hop: the relay itself reads everything. For
the two ends to keep what they exchange from the relay, they need encryption
end to end.

### A secure channel over frames

`Sealed<T>` wraps any frame transport `T` (blocking and async). It runs a
[Noise](https://noiseprotocol.org/) handshake end to end, carried as ordinary
frames that the relay forwards without reading them. After that it seals each
outgoing frame and opens each incoming one. The Comline handshake runs on top,
already encrypted:

```text
Noise handshake (end to end, relayed as opaque frames)
  → comline.handshake@2, sealed
    → calls, sealed
```

- **Built on an existing protocol:** Noise, through the `snow` crate in Rust.
  Comline designs no cryptography of its own.
- **Comline specifies it, unlike TLS.** TLS is a standard every language already
  has. "Noise over Comline frames" isn't, so for two runtimes to interoperate,
  `comline.sealed@1` fixes:
  - the pattern and suite, proposed as `Noise_XX_25519_ChaChaPoly_BLAKE2s`, with
    `IK` for a caller that already knows the peer's static key;
  - the **prologue**, which binds the route, so a relay can't splice two
    sessions together;
  - how handshake messages are put in frames, and how sealed frames are laid out;
  - nonces and rekeying.
- **Picked out of band, like TLS.** Both ends are configured for it (an
  endpoint, a config value). It isn't negotiated: a peer that isn't expecting it
  fails at once with garbage, as a plain client does against a TLS port.
- **Datagram transports carry the nonce.** Over a stream, nonces are implicit
  counters. A datagram transport can lose or reorder frames, so each sealed frame
  carries its counter, and the receiver keeps a replay window, as WireGuard does.
- **Sealing costs space.** Each frame grows by the AEAD tag (16 bytes) and, on
  datagrams, the counter. `Sealed<T>` reports `T::max_frame()` minus that as its
  own limit, so the connection checks frames against what will really fit. A
  declared [transport budget](transports.md#a-budget-not-discovery) has to allow
  for it too.

### Fan-out is a different problem

A broker that delivers one message to **many** receivers doesn't fit pairwise
sealing:

- one Noise session per receiver doesn't scale;
- a single shared key lets any member pose as any other;
- members joining and leaving need rekeying.

That is group keying, which [MLS](https://www.rfc-editor.org/rfc/rfc9420) solves,
and it would be `comline.group@1`. It also needs something Comline doesn't
have: a publish/subscribe model. Today a connection has two peers, and the
handshake compares one peer's schema with the other's. A publisher can't run a
handshake with subscribers it doesn't know about.

**So group sealing is parked** until a publish/subscribe design exists. The
credential design below leaves room for group membership as a credential.

## Who the peer is

### Security layers

Every layer that secures a connection, or forwards it, reports what it
established. Illustrative; the names aren't settled:

```rust
/// One layer under a connection: TLS, Noise sealing, a relay hop, an OS socket.
pub trait SecurityLayer: Send + Sync {
    /// What this layer guarantees: confidentiality, integrity, an authenticated peer.
    fn facts(&self) -> SecurityFacts;
    /// What this layer verified about the peer, if anything.
    fn credential(&self) -> Option<&dyn PeerCredential>;
    /// Whether this layer is a relay: the peer beyond it isn't the one it reached.
    fn is_relay(&self) -> bool { false }
}

/// A verified credential. Downcast to the concrete type to read it.
pub trait PeerCredential: Any + Send + Sync {
    /// "x509", "noise-25519", "os-peer", …
    fn kind(&self) -> &str;
}
```

- **The credential kinds are open.** The runtime ships some, each behind its
  feature:
  - `X509Chain`: DER, leaf first;
  - `NoiseStaticKey`;
  - `OsPeer`: the [IPC](ipc.md#who-the-peer-is) process, user and group.

  Other crates add their own (SPIFFE SVIDs, hardware attestation) without
  waiting for a runtime release.
- **Only what was verified.** A layer reports a credential only once it has
  checked it: a TLS chain after rustls verified it against the user's config, a
  Noise key after the handshake proved possession. A certificate that was merely
  presented never shows up.
- **Raw, not parsed.** A credential is what the layer verified, unchanged.
  Turning it into "who this is" is policy, and belongs to the
  [resolver](#from-credentials-to-an-identity).

### The layer stack

A transport reports its layers as a **stack**, innermost last. Each adapter adds
itself on top of what the transport it wraps reports, so `Sealed<Relay<Tls<Tcp>>>`
reports TLS, then the relay, then the seal.

**Whether a layer reaches the real peer follows from its place in the stack.**
A layer can't tell on its own: TLS doesn't know a relay is behind it.

- Layers inside the innermost relay are **end to end**.
- That relay, and the layers outside it, cover **only the hop**.
- With no relay in the stack, the hop *is* the peer, so plain TLS straight to a
  peer counts as end to end.

**Where the stack comes from:**

- **Blocking:** `Transport` gains `fn layers(&self) -> LayerStack`, empty by
  default.
- **Async:** `AsyncTransport` is a blanket trait over `Stream + Sink` today, with
  no methods to give a default to. The leaning is to make it a real trait with a
  defaulted `layers()`. Comline's transports implement it, and a custom one adds
  a one-line `impl`. The alternative is passing the stack in
  `ConnectionOptions`, beside the transport.

### From credentials to an identity

An `IdentityResolver` turns the stack into the application's own idea of who
the peer is:

```rust
pub trait IdentityResolver: Send + Sync {
    type Identity: Send + 'static;
    fn resolve(&self, layers: &LayerStack) -> Result<Self::Identity, Refused>;
}
```

- **It runs once, at accept and at connect,** after the security layers finish
  and before the Comline handshake.
- **It's also the authorization check.** Returning `Refused` drops the peer
  before any schema metadata goes out.
- **Its identity goes into `Extensions`,** beside the stack. Handlers read it
  with `conn.extensions().get::<MyIdentity>()`.
- **A default resolver ships with the `tls` feature.** It reads the leaf
  certificate's subject alternative names. Anything else, such as SPIFFE IDs,
  pinned keys or the common name, is the user's resolver.

### Other languages and the FFI

A `dyn PeerCredential` can't cross the C boundary. Each language runtime defines
its own credential types. The FFI exposes each layer's facts, its credential's
`kind()` and the bytes the credential was verified from. Conformance covers only
the facts and the kinds Comline ships. What a credential means is local policy.

## Requiring a secure channel

An application states what it needs, as a predicate over the layer stack:

```rust
ConnectionOptions::new()
    .require(Security::confidential())   // end to end unless .hop_only()
```

A connection whose stack doesn't satisfy it is refused before the Comline
handshake.

- **End to end by default.** Through a relay, TLS to the relay satisfies only a
  `hop_only()` requirement. Otherwise a relayed connection would pass while the
  relay reads everything.
- **Transports report their own facts.** A transport that misreports them is
  user code, like any other.

| Transport | Confidential | Peer authenticated |
|---|---|---|
| `InMemory` | yes: it never leaves the process | yes, as the same process |
| Unix socket, pipe | yes: it never leaves the machine | yes, by the OS (`OsPeer`) |
| `Tcp`, **loopback included** | no | no |
| TLS | yes | when a certificate is verified: the server always, the client with mTLS |
| `comline.sealed@1` | yes | yes, by static key |

**Loopback TCP isn't secure.** Another process or container on the machine can
reach it. A service mesh is a legitimate exception: Istio or Linkerd end mTLS in
a sidecar, so the application sees plain TCP on localhost over a channel that is
secure. For that, `trust_channel(reason)` adds a **synthetic layer**:
confidential, stated out of band, with the reason. It shows in the stack and in
logs, so the exception is never hidden.

### In steps

1. **Per connection, local:** `ConnectionOptions::require`. Nothing changes on
   the wire.
2. **Per protocol, through [connection sets](named-connections/index.md):** a
   protocol that requires a secure channel is left out of the set over one that
   isn't, as a refused protocol is today, and the rest of the connection works.
3. **In the schema:** an annotation such as `@confidential` on a protocol, so
   both ends enforce it and generated clients refuse before connecting. It names
   a property, not a transport, so transports stay out of the contract. Its own
   proposal, once steps 1 and 2 have been used.

**The peer isn't told why it was refused.** It sees a generic refusal; the
specific cause stays in the local error and logs. A detailed trust refusal helps
whoever is probing, as "unknown user" against "wrong password" does, so
`comline.handshake@2` gets no refusal reason for one
([decided 2026-12-19](https://github.com/ComlineProject/runtime/issues/148#issuecomment-7863286611)).
Compatibility refusals still name their reason, since both ends already
exchanged what they're worked out from.

## Split out of this page

- **Compression,** its own proposal: a frame transform negotiated in
  `comline.handshake@2`. What's agreed so far:
  - the handshake itself is never transformed;
  - the frame limit applies to the **decoded** size, enforced while decoding, so
    a small frame can't expand without bound;
  - each frame is compressed on its own, with a flag in the frame, and only
    where asked for (per call or per function), since a dictionary shared
    across frames that mix secrets with attacker-controlled data is the
    CRIME/BREACH pattern.

  This also separates the frame interceptors in
  [Connections](connections.md#per-connection-state-and-interceptors): logging
  and byte counts **observe** frames and stay interceptors. Compression
  **changes** them, so the peer must agree to it.
- **Group sealing,** `comline.group@1` over MLS: parked until there's a
  publish/subscribe design ([above](#fan-out-is-a-different-problem)).

## Rollout

| Step | Where | Changes the wire |
|---|---|---|
| Framing generic over the stream, with `ReadTimeout` | runtime | no |
| Layer stack, `SecurityLayer`, `PeerCredential`, `IdentityResolver`, into `Extensions` | runtime | no |
| `tls` feature: rustls `connect` / `accept` with a deadline, default SAN resolver | runtime | no |
| `ConnectionOptions::require`, `trust_channel` | runtime | no |
| `comline.sealed@1` specified, with test vectors | docs, conformance | yes, its own entry |
| `Sealed<T>` | runtime | yes |
| Guides: TLS, mTLS, sealing through a relay | docs | no |
| Per-protocol requirements through connection sets | runtime, generation | no |

The TypeScript runtime follows with the same layer model over its own
transports.

## Alternatives considered

| Alternative | Why not |
|---|---|
| TLS negotiated in the Comline handshake (STARTTLS) | an in-band upgrade can be stripped; TLS from the first byte can't |
| TLS built into `Tcp` | ties TLS to one transport; framing generic over the stream gives every transport TLS, and other secure streams too |
| Frame encryption as a negotiated frame transform | the Comline handshake would run in the clear, so a relay reads all its metadata |
| A Comline-designed encryption scheme | Noise is analysed and implemented in many languages |
| A closed enum of credentials | every new kind would need a runtime release |
| A parsed identity instead of raw credentials | which name is "the identity" is policy; raw credentials lose nothing |
| Loopback TCP counted as secure | other local processes can reach it; `trust_channel` covers meshes explicitly |
| A hop requirement by default | a relayed connection would pass while the relay reads everything |

## Open

- **The Noise pattern:** `XX` alone, or `IK` as well; rekeying interval.
- **A marker for `comline.sealed@1`:** whether a sealed connection starts with a
  recognisable first frame, so a misconfigured peer gets a clear error instead
  of garbage.
- **`AsyncTransport`:** a real trait with `layers()`, or the stack passed in
  `ConnectionOptions`.
- **Relays that don't say so:** a forwarding transport that doesn't mark itself
  as a relay makes the stack treat TLS to it as end to end. The transport guide
  has to require relays to mark themselves; whether anything can check it is
  open.
- **`native-tls`:** whether a second TLS feature, using the platform's TLS, is
  worth having beside rustls.
- **The FFI shape** of a layer stack.
