# Framings

A **framing** wraps a call or a reply around the bytes a [format](formats.md)
produced. It decides how a message says which function it calls, which
request a reply answers, and whether the reply is a result, a schema error or
a fault. It doesn't decide how the parameters themselves are encoded; that's
the format.

The official framings are `datagram@3` (the default), `datagram@2`, the
lockstep `datagram` and `jsonrpc`. Their exact bytes are in the
[Framings reference](../../reference/wire/framings/index.md).

A framing is an [encoding](encodings.md), so it's declared, profiled, proven
and mapped the way every encoding is. This page covers what's particular to a
framing.

## Declare and use one

Declare it with `kind = "framing"`
([Declare it](encodings.md#1-declare-it)). A package then picks it for its
whole wire in `config.idp`, or one protocol picks it for itself:

```idp title="config.idp"
wire = { framing = "com.acme.lines@1" }
```

```ids
@framing = "com.acme.lines@1"
protocol Billing { /* ... */ }
```

A framing written as a table, `{ name = "com.acme.lines@1" }`, allows no other
key. `method_names` is for JSON-RPC only.

## Its profile

A framing's profile states both of these facts:

| Fact | Values | Says |
| --- | --- | --- |
| `calls` | `by_index`, `by_name`, `by_id` | how a request names the function it calls: by its position in the protocol, by its name, or by a wire number the build assigns |
| `errors` | `by_ordinal`, `by_name` | how an error reply names the error: by its ordinal, or by its name |

`calls` decides which schema changes break the wire. Inserting a function
before others is a breaking change when calls go `by_index`, and not when they
go `by_name` or `by_id`.

A framing that calls `by_id` gets its wire numbers from the package's build
history: generated code for it receives them as the request's
[`facts`](../../reference/generator-protocol.md#generate), so the numbers match
what peers built from other versions use.

See [Write the profile](encodings.md#2-write-the-profile) for the file itself.

## Its vectors

A framing is proven with `request` and `response` cases
([Ops](../../reference/conformance/wire.md#ops)):

- a **`request`** case gives the call (`call_id`, `method`), the
  `request_id`, the `format` and the encoded `params`, and the exact framed
  bytes;
- a **`response`** case gives the `request_id` and an outcome: `ok` with a
  payload, `err` with an error's id and body, or `fault`;
- a **`peer_refusal`** case, if the framing has one, gives the bytes of a peer
  saying it couldn't read a request.

Include rejections, with `"expect": "reject"`: an unknown kind, a truncated
frame, a reply read as a request. See
[Writing vectors](encodings.md#3-writing-vectors) for the file and how to run
it.

## Implementing it

### In Rust

Implement `Framing` from `comline-runtime`. It's generic over the format,
which encodes the parts, while the framing writes what surrounds them:

| Method | Does |
| --- | --- |
| `name` | the versioned name, folded into the handshake so two ends with different framings are caught |
| `encode_request` | frames a call, its request id and its parameters, encoding them with the format, or wrapping them as JSON-RPC does |
| `encode_request_body` | the same around parameters that are already encoded, for a caller that encodes them itself. It writes exactly what `encode_request` writes |
| `decode_request` | parses a request frame. The parameters it returns borrow the frame and decode with the peer's format |
| `encode_response_ok` | frames a result |
| `encode_response_err` | frames a schema error, by its ordinal |
| `encode_response_fault` | frames a fault: the provider failed outside the schema. No body and no ordinal |
| `decode_response` | parses a reply into its request id and its outcome |
| `is_peer_refusal` | optional: whether a frame `decode_response` refused is the peer saying it couldn't read a request |

- A request carries both the function's position and its name. The framing
  writes whichever its `calls` fact says.
- `encode_response_fault` and `encode_request_body` have no default on
  purpose: each framing decides its own wire shape for them. Whatever
  `encode_response_fault` writes, `decode_response` must read back as a fault.
- A framing type must implement `Default`. Generated code names it as a bare
  path, such as `acme_lines::LinesFraming`, so it needs to be a unit struct
  or a constant.

### In TypeScript

Implement `Framing` from `@comline/runtime`:

```ts
interface Framing {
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
a fault has no default shape, and must decode back as a fault.

Generated code builds the class with `new`, imported from the mapping's
`package` ([Map it to a type](encodings.md#5-map-it-to-a-type)).

## Becoming official

A framing becomes official the way every encoding does
([Becoming official](encodings.md#becoming-official)).
