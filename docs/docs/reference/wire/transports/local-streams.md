# Pipes, Unix sockets and stdio

Byte streams between processes on one machine: a Unix domain socket, a named
pipe, or a child process's standard input and output. On the wire they behave
like [TCP](tcp.md).

## Facts

| | |
|---|---|
| Boundaries | none: each frame is `u32` LE length-prefixed, as on TCP |
| Delivery | reliable, in order, never duplicated |
| Largest frame | 16 MiB by default, up to 4 GiB − 1 |
| Either end sends | yes, on a socket or a pair of pipes |
| End | end of file once the other process closes its end or exits |

## Framing and the frame limit

The same as [TCP](tcp.md#framing-and-the-frame-limit): a `u32` prefix, a send
over the limit fails alone, and a prefix over it closes the stream.

## Comline's features

- **Everything works**, as on TCP. A peer on the same machine can't vanish
  silently: when its process exits, the stream ends.
- **Over stdio, the stream must be Comline's alone.** Anything else written to
  standard output, a log line or a stray `print`, lands in the middle of the
  frames and puts the stream out of step. Log to standard error.
- **Passing handles** (file descriptors over a Unix socket) isn't supported.
  The [IPC proposal](../../../proposals/ipc.md) covers it.

## Security

The operating system's: a Unix socket's file permissions, or the parent
process that started the child. Nothing crosses a network.

## In each runtime

- **Rust:** `Framed` is the `Tcp` transport's code over any other byte stream, with
  the same limits and timeouts:

    ```rust
    use std::os::unix::net::UnixStream;
    use comline_runtime::transport::Framed;

    let transport = Framed::over(UnixStream::connect("/run/mail.sock")?);
    ```

    With the `tokio` feature, `transport::tokio::Framed` does the same for tokio's
    `UnixStream`, or any `AsyncRead + AsyncWrite`.

- **Rust, over a child's pipes:** join the two into one type that is `Read + Write`,
  and wrap it in `NoTimeouts`: `Framed::over(NoTimeouts(pipes))`. A pipe has no
  timeouts, so a call waits for as long as the peer takes, and so does the handshake.
- **C ABI:** a connection opened with `stream = 1` reads and writes the prefix itself.
- **TypeScript:** none ships. Write one on Node's `net.Socket`, adding the prefix
  yourself.

`Framed` came with [runtime#270](https://github.com/ComlineProject/runtime/pull/270).
A generated crate has it once its generator uses a runtime that recent.
