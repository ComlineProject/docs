# Transports

A **transport** moves frames between two ends: TCP, a WebSocket, a pipe, a
queue. It doesn't change the bytes a format or envelope produce, so it needs no
name, profile or declaration. It is code you pass in at the call site, and the
handshake never sees which one it is.

A transport carries **whole frames**. A medium that has message boundaries
carries one frame per message. A byte stream has none, so it adds a `u32`
little-endian length prefix per frame, as the runtime's own TCP transport does.
The [conformance reference](../../reference/conformance/wire.md#stream-framing)
has the exact rules. What each kind of transport means for Comline's features,
from loss to calls in both directions, is in the
[Transports reference](../../reference/wire/transports/index.md).

## Rust

Implement `Transport` for blocking use:

```rust
use comline_runtime::contract::{RuntimeError, TransportOp};
use comline_runtime::transport::Transport;

impl Transport for Pipe {
    fn send(&mut self, frame: &[u8]) -> Result<(), RuntimeError> {
        self.tx.send(frame.to_vec()).map_err(|_| RuntimeError::closed(TransportOp::Send))
    }

    fn recv(&mut self, buf: &mut Vec<u8>) -> Result<(), RuntimeError> {
        let frame = self.rx.recv().map_err(|_| RuntimeError::closed(TransportOp::Recv))?;
        buf.clear();
        buf.extend_from_slice(&frame);
        Ok(())
    }
}
```

| Method | Contract |
|---|---|
| `send(&mut self, frame)` | Send one frame. The peer receives it at most once (below). |
| `recv(&mut self, buf)` | Receive the next frame into `buf`, which the caller clears and reuses. Return `RuntimeError::closed(TransportOp::Recv)` once the peer is gone: a serve loop stops on it without an error. Any other failure is `RuntimeError::Transport` with another cause (`RuntimeError::io` maps a `std::io::Error`). |
| `recv_timeout(&mut self, buf, timeout)` | Optional. `Ok(true)` if a frame was read, `Ok(false)` if the timeout passed first. The default blocks and ignores the timeout, so a transport with no clock still works but can't honour a per-call deadline. |
| `max_frame(&self)` | Optional. The largest frame you send or receive. Defaults to 16 MiB (`DEFAULT_MAX_FRAME`), the same in every Comline runtime. |

**Frame limits belong to the transport.**

- Sending a frame over the limit is `RuntimeError::FrameTooLarge` with nothing
  written, and the transport keeps working.
- Receiving one is `FrameTooLarge` too, refused before anything is allocated
  for it. On a byte stream you are out of step past it, so close the transport:
  later calls return `RuntimeError::Transport`.

**Each frame at most once.** You may lose a frame, but never deliver one
twice: the connection takes every request it receives as a new call, and
doesn't check its request id against those it has seen. Over a medium that
duplicates or retransmits, such as UDP, number the frames and drop a number
you've already delivered. See [UDP](../../reference/wire/transports/udp.md).

For async code, an `AsyncTransport` is any type that is a `Stream` of
`Result<Vec<u8>, RuntimeError>`, a `Sink<Vec<u8>, Error = RuntimeError>`, and
`Send + Unpin + 'static`. The trait is implemented for every such type, so
there is nothing to implement by name. The stream ends, or yields an error,
once the peer is gone.

For tests, the runtime ships `InMemory` (from `duplex()`) and
`AsyncInMemory` (from `async_duplex()`), which hold frames to the same limit a
socket does.

### Over a byte stream

A byte stream needs no `Transport` of its own. `Framed` adds the length prefix, the
frame limit and the timeouts to any of these:

| The stream | What to write |
|---|---|
| `TcpStream` | `Tcp::new(stream)` |
| `UnixStream` | `Framed::over(stream)` |
| any other `Read + Write`, without timeouts | `Framed::over(NoTimeouts(stream))` |
| one of your own, with timeouts | implement `ByteStream`, then `Framed::over(stream)` |
| tokio's `AsyncRead + AsyncWrite` | `transport::tokio::Framed::over(stream)` |

`ByteStream` is `Read + Write` and four methods:

| Method | Contract |
|---|---|
| `set_read_timeout(&mut self, timeout)` | How long each `read` may wait, or `None` for as long as it takes. |
| `set_write_timeout(&mut self, timeout)` | The same for each `write` and `flush`. |
| `shut_down(&mut self)` | End the stream both ways. Called when it's out of step, so that the peer notices at once. |
| `gathers_writes(&self)` | Optional. Whether `write_vectored` sends all its buffers in one write. The default, `false`, copies a small frame behind its length first, so that the two still go out together. |

- **A timeout covers everything the operation waits for.** A TLS read can also write to
  the socket, and a write can read, so a TLS stream sets both of the socket's timeouts
  in each method.
- **`NoTimeouts` really has none.** A peer that never answers the handshake blocks the
  connect forever.

## TypeScript

```ts
interface Transport {
  send(frame: Uint8Array): Promise<void>;
  recv(): Promise<Uint8Array>;
}
```

- **`send` lends the frame until its promise settles.** Resolve only once the
  transport no longer needs `frame`: it is written out, or copied if you queue
  it or hand it on. The caller may reuse or overwrite the buffer the moment
  `send` settles, so the runtime can encode the next frame into the same one.
- **`recv` resolves with the next frame**, which then belongs to its receiver;
  don't touch it again. Reject with `RuntimeError("transport")` once the peer
  is gone and the queue is drained.
- Each `send` delivers exactly one frame to the peer's next `recv`, and at
  most once: a request received twice runs twice. A stream transport has to
  add its own boundaries.

The built-in in-memory transport copies each frame (`frame.slice()`) for
exactly this reason.

## Testing one

- Run a client and a server over your transport and make a call. The
  handshake is the first thing to cross it.
- Send a frame over the limit and check the error is
  `FrameTooLarge` and the transport still works (Rust).
- Close one end and check the other fails with a transport error instead of
  hanging.
