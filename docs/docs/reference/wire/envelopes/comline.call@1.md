# `comline.call@1`

This is the first version of the `comline.call` envelope.

It is a **lockstep** envelope, therefore it cannot be used for connections.

## Facts

<!-- facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Value |
| --- | --- | --- |
| `calls` | How a request names the function it calls. | `by_index`: by the function's position |
| `directions` | Whether a frame says if it's a request or a response. | `one`: it doesn't |
| `errors` | How an error response names its error. | `by_ordinal`: by its position in the declaration |
| `payload` | What an envelope needs of a payload, which a format's `output` must fit. | `opaque`: any bytes, carried as they are |
| `protocol` | Whether a request's frame names the protocol it calls into. | `unnamed`: it doesn't: a call names only its function |

<!-- facts:end -->
