# Envelopes

A **envelope** wraps a call or a reply around the bytes a [format](formats.md)
produced. It decides how a message says which function it calls, which
request a reply answers, and whether the reply is a result, a schema error or
a fault. It doesn't decide how the parameters themselves are encoded; that's
the format.

The official envelopes are `comline.call@3` (the default), `comline.call@2`, the
lockstep `comline.call@1` and `jsonrpc@1`. Their exact bytes are in the
[Envelopes reference](../../reference/wire/envelopes/index.md).

An envelope is a [wire entry](wire.md), so it's declared, profiled, proven
and mapped the way every wire entry is. This page covers what's particular to a
envelope.

## Declare and use one

Declare it with `kind = "envelope"`
([Declare it](wire.md#1-declare-it)). A package then picks it for its
whole wire in `config.idp`, or one protocol picks it for itself:

```idp title="config.idp"
wire = { envelope = "com.acme.lines@1" }
```

```ids
@envelope = "com.acme.lines@1"
protocol Billing { /* ... */ }
```

An envelope written as a table, `{ name = "com.acme.lines@1" }`, allows no other
key. `method_names` is for JSON-RPC only.

## Its profile

An envelope's profile states every one of these facts:

<!-- envelope-facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Values |
| --- | --- | --- |
| `calls` | How a request names the function it calls. | `by_index`: by the function's position<br>`by_name`: by the function's name<br>`by_id`: by the protocol's and function's wire numbers |
| `directions` | Whether a frame says if it's a request or a response. | `both`: it does, so calls can go both ways on one transport<br>`one`: it doesn't |
| `errors` | How an error response names its error. | `by_ordinal`: by its position in the declaration<br>`by_name`: by its name |
| `payload` | What an envelope needs of a payload, which a format's `output` must fit. | `opaque`: any bytes, carried as they are<br>`json`: JSON text, written into the frame |
| `protocol` | Whether a request's frame names the protocol it calls into. | `named`: it does, by number or wire id, so several protocols can share one transport<br>`unnamed`: it doesn't: a call names only its function |

<!-- envelope-facts:end -->

`calls` decides which schema changes break the wire. Inserting a function
before others is a breaking change when calls go `by_index`, and not when they
go `by_name` or `by_id`.

An envelope that calls `by_id` gets its wire numbers from the package's build
history: generated code for it receives them as the request's
[`facts`](../../reference/generator-protocol.md#generate), so the numbers match
what peers built from other versions use.

`directions` and `protocol` decide how a protocol runs:

| `directions` | `protocol` | A protocol on the envelope runs |
| --- | --- | --- |
| `both` | `named` | on a [connection](../../guides/idl/protocol.md#calls-in-both-directions), which it can share with others |
| `both` | `unnamed` | in lockstep, one call at a time, unless a protocol on the same envelope is provided by the client: then on a connection |
| `one` | either | in lockstep, so the client can't provide it |

A connection uses another type than lockstep does: see
[Implementing it](#implementing-it).

`payload` decides which format it takes. With `opaque` that is the package's,
whatever it writes. With `json` the format has to write JSON
([a format's `output`](formats.md#its-profile)).

See [Write the profile](wire.md#2-write-the-profile) for the file itself.

## Its vectors

An envelope is proven with `request` and `response` cases
([Ops](../../reference/conformance/wire.md#ops)):

- a **`request`** case gives the call (`call_id`, `method`), the
  `request_id`, the `format` and the encoded `params`, and the exact framed
  bytes;
- a **`response`** case gives the `request_id` and an outcome: `ok` with a
  payload, `err` with an error's id and body, or `fault`;
- a **`peer_refusal`** case, if the envelope has one, gives the bytes of a peer
  saying it couldn't read a request.

Include rejections, with `"expect": "reject"`: an unknown kind, a truncated
frame, a reply read as a request. See
[Writing vectors](wire.md#3-writing-vectors) for the file and how to run
it.

## Implementing it

### In Rust

Implement `Envelope` from `comline-runtime`. It's generic over the format,
which encodes the parts, while the envelope writes what surrounds them:

| Method | Does |
| --- | --- |
| `name` | the versioned name, folded into the handshake so two ends with different envelopes are caught |
| `encode_request` | frames a call, its request id and its parameters, encoding them with the format, or wrapping them as JSON-RPC does |
| `encode_request_body` | the same around parameters that are already encoded, for a caller that encodes them itself. It writes exactly what `encode_request` writes |
| `decode_request` | parses a request frame. The parameters it returns borrow the frame and decode with the peer's format |
| `encode_response_ok` | frames a result |
| `encode_response_err` | frames a schema error, by its ordinal |
| `encode_response_fault` | frames a fault: the provider failed outside the schema. No body and no ordinal |
| `decode_response` | parses a reply into its request id and its outcome |
| `is_peer_refusal` | optional: whether a frame `decode_response` refused is the peer saying it couldn't read a request |

- A request carries both the function's position and its name. The envelope
  writes whichever its `calls` fact says.
- `encode_response_fault` and `encode_request_body` have no default on
  purpose: each envelope decides its own wire shape for them. Whatever
  `encode_response_fault` writes, `decode_response` must read back as a fault.
- An envelope whose `directions` are `both` can run on a connection, which takes
  a `ConnectionEnvelope` instead. It frames a request with its protocol's
  number, has one `encode_reply` for every outcome, and one `decode` that says
  whether a frame is a request or a reply.
- An envelope type must implement `Default`. Generated code names it as a bare
  path, such as `acme_lines::LinesEnvelope`, so it needs to be a unit struct
  or a constant.

### In TypeScript

Implement `Envelope` from `@comline/runtime`:

```ts
interface Envelope {
  readonly name: string;
  encodeRequest(call: Call, requestId: bigint, params: Uint8Array): Uint8Array;
  decodeRequest(frame: Uint8Array): DecodedRequest | undefined;
  encodeResponseOk(requestId: bigint, payload: Uint8Array): Uint8Array;
  encodeResponseErr(requestId: bigint, id: number, body: Uint8Array): Uint8Array;
  encodeResponseFault(requestId: bigint): Uint8Array;
  decodeResponse(frame: Uint8Array): DecodedResponse | undefined;
  isPeerRefusal?(frame: Uint8Array): boolean;
}
```

The parameters arrive already encoded, and the rules are the same as in Rust:
a fault has no default shape, and must decode back as a fault. On a connection
the class implements `ConnectionEnvelope`: `encodeRequest`, `encodeReply` and
`decode`.

Generated code builds the class with `new`, imported from the mapping's
`package` ([Map it to a type](wire.md#5-map-it-to-a-type)).

## Becoming official

An envelope becomes official the way every wire entry does
([Becoming official](wire.md#becoming-official)).
