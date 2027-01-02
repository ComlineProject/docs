# `comline.call@2`

This is the second `comline@call` envelope.

It is a **connection** envelope, it does not implement the Envelope trait
which makes it **not possible to be used for lockstep**.

| Frame   | Bytes |
| ---     | ---   |
| request | `00`, protocol (varint), call id (`u16` LE), request id (`u64` LE), arguments |
| reply   | `01`, protocol (varint), request id (`u64` LE), outcome |

- The **call id** is the function's position in its protocol, and the
  **protocol** number is the protocol's position in the package. Both ends
  share them because `comline.handshake@1` refuses a peer whose IR differs.

- Reordering or inserting functions therefore changes what a call
  addresses: the profile states `calls = by_index`.

## Facts

<!-- facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Value |
| --- | --- | --- |
| `calls` | How a request names the function it calls. | `by_index`: by the function's position |
| `directions` | Whether a frame says if it's a request or a response. | `both`: it does, so calls can go both ways on one transport |
| `errors` | How an error response names its error. | `by_ordinal`: by its position in the declaration |
| `payload` | What an envelope needs of a payload, which a format's `output` must fit. | `opaque`: any bytes, carried as they are |
| `protocol` | Whether a request's frame names the protocol it calls into. | `named`: it does, by number or wire id, so several protocols can share one transport |

<!-- facts:end -->
