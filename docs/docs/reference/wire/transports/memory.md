# In-memory

Two ends in one process, joined by a channel: for tests, examples, and a
consumer and provider built into the same binary.

## Facts

| | |
|---|---|
| Boundaries | messages: one frame per send |
| Delivery | reliable, in order, never duplicated |
| Largest frame | the limit you set, 16 MiB by default; the channel has no ceiling of its own |
| Either end sends | yes |
| End | dropping one end ends the other's receiving |

## Framing and the frame limit

No prefix: the channel keeps each frame whole. The ends hold frames to the
same limit a socket does, so what works in memory works over TCP:

- a send over the limit is `FrameTooLarge`, with nothing sent;
- a received frame over it (the other end was given a higher limit) is
  `FrameTooLarge` and closes this end, as a stream would.

## Comline's features

Everything works, since nothing is lost, reordered or duplicated: the
handshake, every envelope, calls in both directions, and every return form.
A call's `@timeout_ms` is honoured in Rust.

## In each runtime

- **Rust:** `duplex()` returns a crossed pair of `InMemory`, and
  `async_duplex()` a pair of `AsyncInMemory`. `InMemory::try_recv` reads
  without blocking, for pumping both ends on one thread, or to check that a
  one-way call drew no reply. `with_max_frame` sets the limit.
- **TypeScript:** `duplex()` returns a pair of in-memory transports. Each
  frame is copied, since `send` only lends it
  ([the contract](../../../developer/extending/transports.md#typescript)).
