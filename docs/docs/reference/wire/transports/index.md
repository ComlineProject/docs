# Transports

A **transport** carries whole frames between two ends. The format, envelope
and handshake decide what the bytes are; the transport only moves them, so it
isn't declared in `config.idp` and the handshake never sees which one it is.
You choose it in code, when you connect.

Transports still differ in ways Comline feels: whether frames can be lost,
reordered or duplicated, how large one can be, and whether either end can
send at any time. Each page here states those facts for one transport and
what follows from them for Comline's features. To write your own, see
[Extending → Transports](../../../developer/extending/transports.md).

## What every transport must give

- **Whole frames.** Each frame arrives as it was sent, or not at all. A medium
  with message boundaries (UDP, a WebSocket) carries one frame per message. A
  byte stream (TCP, a pipe) has none, so it **frames** them: a `u32`
  little-endian length, then the frame
  ([stream framing](../../conformance/wire.md#stream-framing)).
- **Each frame at most once.** A transport may lose a frame, but never
  delivers one twice. Comline takes every request it receives as a new call,
  so a transport over a medium that duplicates or retransmits frames, such as
  UDP, drops the copies itself.
- **Intact bytes.** Comline checks that a frame decodes, not that it arrived
  unchanged. A corrupted frame that still decodes is accepted.
- **A frame limit.** By default 16 MiB, the same in every runtime. Sending a
  frame over it is `FrameTooLarge` with nothing sent, and the call fails
  alone. Receiving one is `FrameTooLarge` too, refused before anything is
  allocated for it; a byte stream is out of step past it, so it closes.
- **An end.** Once the peer is gone, receiving fails with
  `RuntimeError::Transport`.

## What Comline does on any transport

- **Replies are matched by request id.** A reply nobody waits on any more,
  because its call timed out or the reply came twice, is dropped as stale.
- **Requests are not deduplicated.** Comline doesn't check a request's id
  against those it has seen: that's the transport's job (above), since only
  a transport over a duplicating medium needs it.
- **Calls run at most once.** Comline never retries. A call that got no reply
  may or may not have run.
- **Waiting is unbounded by default.** A call waits for its reply until the
  transport fails, unless the function has
  [`@timeout_ms`](../../../guides/idl/annotations.md). Rust honours it;
  TypeScript doesn't yet
  ([comline-typescript#193](https://github.com/ComlineProject/comline-typescript/issues/193)). The handshake has its own deadline,
  after which it fails with `Timeout`: in Rust, 10 s on TCP and any other byte
  stream with timeouts, and on an async connection with a timer, and whatever a transport you write sets.
- **The blocking driver nests calls**, and a reply has to answer the
  innermost call this side waits on. A reply is only sent after the frames it
  depends on, so a transport that reorders can't break that rule; what it can
  change is the order a peer handles independent requests in, such as two
  one-way calls. The async driver has several calls in flight and takes
  replies in any order.

## The transports

| Transport | Boundaries | Loses | Reorders | Duplicates | Largest frame | Either end sends | Ships in |
|---|---|---|---|---|---|---|---|
| [In-memory](memory.md) | messages | no | no | no | the limit you set | yes | Rust, TypeScript |
| [TCP](tcp.md) | stream, `u32` prefix | no | no | no | up to 4 GiB − 1 | yes | Rust |
| [Pipes, Unix sockets, stdio](local-streams.md) | stream, `u32` prefix | no | no | no | up to 4 GiB − 1 | yes | Rust |
| [UDP](udp.md) | messages | **yes** | **yes** | **yes** | 65,507 B; about 1,200 B in practice | yes | none yet |
| [WebSocket](websocket.md) | messages | no | no | no | the library's or server's limit | yes | none yet |
| [HTTP](http.md) | request and response | no | per request | no | body limits | **no**: only the client | none yet |

## Comline's features on each

| | In-memory | TCP | Local streams | UDP | WebSocket | HTTP |
|---|---|---|---|---|---|---|
| Handshake | yes | yes | yes | times out if a frame is lost | yes | no connection to run it on |
| Calls in both directions | yes | yes | yes | yes | yes | **no** |
| One-way calls | delivered | delivered | delivered | may be lost unnoticed | delivered | delivered, with an empty response |
| A lost reply | – | – | – | a timeout, or waits forever | – | a failed request |
| A duplicated request | – | – | – | dropped by the transport | – | – |

"–" means the transport doesn't lose or duplicate frames, so the case doesn't
arise.

## Declaring a transport

Nothing declares a transport today. The [Transports
proposal](../../../proposals/transports.md) would let a schema's author and its
consumer declare one for each connection, so that what it can't carry is refused at
build.
