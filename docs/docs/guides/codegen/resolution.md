# Resolution

## Envelopes

Which envelope is used for a whole package or a connection is decided at build it.
A protocol's own `@envelope` wins; otherwise it gets the
package's `wire.envelope`, else `comline.call@2` — see
[Protocols](../../guides/idl/protocol.md#annotations). The result is baked into
the generated code: there's no envelope argument to swap it at the call site.

```ids
@envelope = "jsonrpc@1"
protocol Mail {
    function send_message(message: Message) -> string ! RecipientNotFound;
}
```

Four envelopes exist:

- **`Call3Envelope`** (`comline.call@3`, the default): every frame says whether
  it's a request or a reply, and which protocol it's for, so protocols run on
  a [connection](../../languages/rust/connections.md), where either end can call and one transport
  carries them all. Calls are addressed by
  [wire number](../../reference/versioning.md#number).

- **`Call2Envelope`** (`comline.call@2`): the same, with calls addressed by
  position. The default before `comline.call@3`.

- **`Call1Envelope`** (`comline.call@1`): the lockstep
  envelope. A client sends a request and reads the next frame as its reply, one
  protocol per transport. A protocol on it gets a `<Proto>Client` and a
  `<Proto>Dispatcher` with their own `connect` / `serve`
  ([Client & server](../../languages/rust/lockstep-client-and-server.md)).

- **`JsonRpcEnvelope`**: a [JSON-RPC 2.0](https://www.jsonrpc.org/specification)
  wire shape.
