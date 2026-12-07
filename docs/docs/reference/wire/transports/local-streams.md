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

None ships. In Rust, a `Transport` around a `UnixStream` or a child's pipes is
the `Tcp` transport's code with another stream: `contract::stream` has the
prefix helpers (`put_prefix`, `frame_len`, `PREFIX_LEN`). Through the C ABI, a
connection opened with `stream = 1` reads and writes the prefix itself.
