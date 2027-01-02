# `comline.call@3`

| Frame    | Bytes                                                                                      |
|  ---     |  ---                                                                                       |
| request  | `00`, protocol number (varint), function number (varint), request id (`u64` LE), arguments |
| reply    | `01`, protocol number (varint), request id (`u64` LE), outcome (as `comline.call@2`)           |

- The numbers are the **wire numbers** core gives each protocol and
  function (core#127): unique in their scope, binding from `comline
  package release`, and never reused once retired. Reordering or inserting
  functions doesn't move them, so the profile states `calls = by_id`.
- A reply is byte for byte a `comline.call@2` reply.
- It's meant for [`comline.handshake@2`](../handshakes/comline.handshake@2.md), which checks
  compatibility by those same numbers.

For example, a call to function 3 of protocol 0, request id 42, with the
JSON arguments `[7,"x"]`:

```text
00 00 03 2a00000000000000 5b372c2278225d
```

Function 300 of protocol 300 is `00 ac02 ac02 …`, and 65535 is `ff ff 03`.

## Facts

<!-- facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Value |
| --- | --- | --- |
| `calls` | How a request names the function it calls. | `by_id`: by the protocol's and function's wire numbers |
| `directions` | Whether a frame says if it's a request or a response. | `both`: it does, so calls can go both ways on one transport |
| `errors` | How an error response names its error. | `by_ordinal`: by its position in the declaration |
| `payload` | What an envelope needs of a payload, which a format's `output` must fit. | `opaque`: any bytes, carried as they are |
| `protocol` | Whether a request's frame names the protocol it calls into. | `named`: it does, by number or wire id, so several protocols can share one transport |

<!-- facts:end -->
