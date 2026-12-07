# TCP

A reliable, ordered byte stream between two hosts. The transport Comline's
Rust runtime ships for networks.

## Facts

| | |
|---|---|
| Boundaries | none: a byte stream, so each frame is `u32` LE length-prefixed |
| Delivery | reliable, in order, never duplicated, while the connection lasts |
| Integrity | TCP's 16-bit checksum only; TLS adds a real one |
| Largest frame | 16 MiB by default, up to 4 GiB − 1, what the prefix can state |
| Either end sends | yes |
| End | a close or reset ends receiving; a peer that vanishes silently isn't noticed until a write fails |

## Framing and the frame limit

Each frame is `[len: u32 LE][len bytes]`
([stream framing](../../conformance/wire.md#stream-framing)).

- **Sending over the limit** is `FrameTooLarge`, with nothing written. The
  connection keeps working and the call fails alone.
- **Receiving a prefix over the limit** is `FrameTooLarge`, before the body is
  read or allocated. The stream is out of step past it, so the transport shuts
  the socket down, and every later call returns `RuntimeError::Transport`.
- **Both ends need a limit at least as large as the frames they exchange.** A
  peer that refuses a frame closes the connection.

## Comline's features

- **Everything works:** the handshake, every envelope, calls in both
  directions, several protocols on one connection, and every return form.
- **One stream carries everything.** A large frame delays every frame behind
  it, whatever protocol it belongs to.
- **A dead peer can go unnoticed.** After a power loss or a dropped network
  path, nothing arrives and nothing fails. A call without `@timeout_ms` then
  waits forever; give long-lived connections a timeout, or turn on TCP
  keepalive on the socket.
- **Latency.** The runtime doesn't set `TCP_NODELAY`, so Nagle's algorithm can
  hold back a small frame while an earlier one is unacknowledged. For
  request and reply traffic, set it yourself on the socket
  ([runtime#134](https://github.com/ComlineProject/runtime/issues/134)).

## Timeouts

- **Blocking (`Tcp`):** `@timeout_ms` sets a read timeout on the socket. If it
  expires part-way through a frame, the stream is out of step, and the runtime
  doesn't close it for you: treat a timed-out call as the end of the
  connection, and drop the `Tcp` ([runtime#133](https://github.com/ComlineProject/runtime/issues/133)).
- **Async (tokio's `Tcp`):** the connection's timer gives the call up, and the
  transport keeps reading whole frames, so a late reply is dropped as stale and
  the connection stays usable.

## Security

None of its own: frames travel in the clear, and the handshake checks that both
ends agree on the schema, not who they are. Run it inside TLS, with a
`Transport` you write around the TLS stream; the runtime doesn't ship one.

## In each runtime

- **Rust:** `Tcp::connect(addr)`, or `Tcp::new(stream)` around a
  `TcpListener`'s accepted stream. With the `tokio` feature,
  `transport::tokio::Tcp` is the async version, framed the same way, so the
  two talk to each other; `transport::tokio::timer()` is its clock for
  `AsyncConnection::set_timer`. `with_max_frame` sets the limit on either;
  give an `AsyncConnection` the same value with `set_max_frame`. `stream()`
  reaches the socket, for `set_nodelay` and the like.
- **TypeScript:** none ships. Write one on Node's `net.Socket`, adding the
  prefix yourself.
