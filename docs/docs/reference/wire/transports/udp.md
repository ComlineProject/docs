# UDP

Datagrams between hosts, with no connection and no delivery guarantee. Nothing
in Comline makes up for that yet, so each fact below reaches the calls.

## Facts

| | |
|---|---|
| Boundaries | messages: one frame per datagram, no prefix |
| Delivery | **may lose, reorder or duplicate** datagrams |
| Integrity | a 16-bit checksum, optional on IPv4 |
| Largest frame | 65,507 B on IPv4 and 65,527 B on IPv6; about 1,200 B in practice (below) |
| Either end sends | yes |
| End | **none:** nothing says the peer is gone |

## The frame limit is a budget

A datagram larger than the path's MTU, often 1,472 B of payload on Ethernet,
is fragmented by IP, and losing any fragment loses the whole frame; some
networks drop fragments outright. So pick a budget every path carries, such as
the 1,200 B QUIC assumes, and make it the transport's `max_frame`:

- **A call over the budget** fails alone with `FrameTooLarge`, before a
  request id is spent.
- **A reply over it** is answered with a fault instead.
- **Comline never splits a frame.** Keep messages under the budget with
  [bounds](../../../guides/idl/types.md#bounds), or split large data yourself.

The bounds on a schema's types give every message a worst-case size; checking
that against a transport's limit at build is tracked in
[core#202](https://github.com/ComlineProject/core/issues/202).

## Loss

- **A lost request and a lost reply look the same:** no reply. With
  `@timeout_ms` the call fails with `Timeout`; without it, the call **waits
  forever**. Give every function a timeout on UDP.
- **The caller can't tell whether the call ran.** Comline never retries, since
  retrying could run it twice. Retry only calls that are safe to repeat.
- **One-way calls** are lost unnoticed. That suits telemetry, not commands.
- **Errors and faults** travel in replies, so a lost one is a timeout too.
- **A lost handshake frame** fails `connect` or `accept` with `Timeout` once
  the handshake's deadline passes, so give the transport one: a blocking
  transport returns it from `handshake_timeout`, and an async connection
  takes it from its builder, given a timer. Then connect again.

## Duplicates and reordering

- **A duplicated request has to be dropped by the transport.** Every
  transport delivers each frame at most once, and Comline takes every request
  as a new call, so a UDP transport numbers its datagrams and drops a number
  it has already delivered, keeping a window of recent ones since they can
  arrive out of order.
- **A duplicated or late reply is dropped** as stale.
- **Reordering** can't overtake a reply with what it depends on, but two
  independent requests, such as one-way calls, may be handled in the opposite
  order from the one they were sent in.

## No connection

A UDP socket takes datagrams from anyone, while a Comline connection has one
peer:

- **Tie each transport to one peer.** On the dialling side, `connect` the
  socket to the server's address, so datagrams from anyone else are dropped.
  A server keeps one transport per client address, and runs the handshake on
  each.
- **Nothing ends.** A peer that leaves just goes quiet, so only timeouts
  notice it. Retire a peer's transport when its calls keep timing out.

## Security

None of its own. Anyone can send a datagram with a forged source address, so
don't answer an unverified peer with a reply much larger than its request,
which turns a server into an amplifier. DTLS adds encryption and
authentication; the runtime doesn't ship it.

## In each runtime

None ships. A `Transport` over `std::net::UdpSocket` sends each frame as one
datagram, sets `max_frame` to the budget, and gives `recv_timeout` a read
timeout. It also numbers its datagrams to drop duplicates (above), which a
bare socket doesn't. Through the C ABI, open the connection with `stream = 0`.
