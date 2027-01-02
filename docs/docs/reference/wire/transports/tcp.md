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
- **Latency.** The Rust runtime sets `TCP_NODELAY` and writes each frame at once, so
  Nagle's algorithm doesn't hold back a small one. `stream().set_nodelay(false)`
  turns it off.

## Timeouts

- **Blocking (`Tcp`):** `@timeout_ms` covers sending and receiving.
    - **Receiving:** a timeout part-way through a frame keeps what was read, and the
      next receive goes on from there. The connection stays usable.
    - **Sending:** a send that stops part-way through a frame, or may have, closes the
      connection, since the peer can't tell where the next frame would start.
- **Async (tokio's `Tcp`):** the connection's timer gives the call up, and the
  transport keeps reading whole frames, so a late reply is dropped as stale and
  the connection stays usable.

## Security

None of its own: frames travel in the clear, and the handshake checks that both
ends agree on the schema, not who they are. Run it inside TLS. The runtime doesn't
ship that yet ([runtime#151](https://github.com/ComlineProject/runtime/issues/151)),
but `Framed` takes [a stream of your own](../../../developer/extending/transports.md#over-a-byte-stream).

## In each runtime

- **Rust:** `Tcp::connect(addr)`, or `Tcp::new(stream)` around a
  `TcpListener`'s accepted stream. With the `tokio` feature,
  `transport::tokio::Tcp` is the async version, framed the same way, so the
  two talk to each other; `transport::tokio::timer()` is its clock for
  `AsyncConnection::set_timer`. `with_max_frame` sets the limit on either;
  give an `AsyncConnection` the same value with `set_max_frame`. `stream()`
  reaches the socket, for `set_nodelay` and the like. `Tcp` is the name of `Framed`
  over a `TcpStream`; the same code runs over
  [other byte streams](local-streams.md#in-each-runtime).
- **TypeScript:** none ships. Write one on Node's `net.Socket`, adding the
  prefix yourself.
