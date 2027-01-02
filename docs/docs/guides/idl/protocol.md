# Protocol

A **protocol** (equivalent terminology to a *service* in Protobuf or an *interface* in Cap'n Proto)
is a set of **functions** that a service serves and a caller can invoke.

```ids linenums="1"
protocol Mail {
    function send_message(message: Message) -> bool;
    function fetch_inbox() -> Message[max 100];
    function poke();
}
```

## Functions

```ids
function NAME( [args] ) [-> ReturnType] [! ErrorName, ...] ;
```

- **Arguments** are `Type` or `name: Type`, comma-separated:
  `function send(Message)` or `function send(msg: Message)`.
- **Return** is `-> Type`; omit it for a one-way call.
- **`! ErrorName`** declares that the function can raise a given
  [`error`](error.md). List several, comma-separated, for a function that
  can fail in more than one way: `! NotFound, Denied`. The name must be an
  `error` — a `struct` or `enum` after `!` is a build error, because only
  an `error` has a wire ordinal to travel as.
- Every function ends with `;`.

```ids linenums="1"
/// Mail API for sending and receiving messages.
protocol Mail {

    @timeout_ms=1000
    function send_message(message: Message) -> char[max 64] ! RecipientNotFound;
}
```

Functions take [docstrings](docstrings.md) (including the `/// @name:` form for
arguments) and `@key=value` annotations.

### One-way, or acknowledged

A function without `->` and one that returns `()` look alike but behave
differently:

```ids linenums="1"
protocol Sensors {
    /// Fire and forget: no reply at all.
    function report(reading: f32);
    /// Waits until the provider has handled it.
    function calibrate() -> ();
}
```

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Provider
    C->>P: report(21.5)
    Note over C: carries on at once
    C->>P: calibrate()
    Note over C: waits
    P-->>C: () or an error
```

| | `function report(…);` | `function calibrate() -> ();` |
|---|---|---|
| Reply | none: a one-way call | an empty reply |
| The caller | continues as soon as the call is sent | waits until the handler finishes |
| Learns it was handled | no | yes, or gets a fault if the handler failed |
| Errors (`! E`) | can't reach the caller | delivered |
| Timeouts | none | apply |
| Under `jsonrpc@1` | a notification, with no `id` | a request, answered with `"result": null` |
| Cost | one frame | two |

Use one-way for events and telemetry, and `-> ()` when the caller needs to
know the call completed. Which forms each envelope and transport supports, and
the build checks planned for them, are in the
[Return forms](../../proposals/return-forms.md) proposal.

## Annotations

A `@key=value` annotation on the `protocol` itself configures the whole service.

```ids linenums="1"
@envelope = "jsonrpc@1"
protocol Mail {
    function send_message(message: Message) -> char[max 64] ! RecipientNotFound;
}
```

- **`@envelope`** picks the wire envelope the generated code uses (what a
  envelope is: [Call systems](../runtime/call-system.md#the-layers)). Without
  it, the protocol takes the package's `wire.envelope` from `config.idp`
  ([Wire defaults](../packages/index.md#wire-defaults)), else `"comline.call@3"`,
  which puts it on a [connection](#calls-in-both-directions) and addresses its
  calls by [wire number](../../reference/versioning.md#number). `"comline.call@2"`
  is the same connection, its calls addressed by position.
  `"jsonrpc@1"` (`json-rpc`, `jsonrpc-2.0`) emits a
  [JSON-RPC 2.0](https://www.jsonrpc.org/specification) stack, and
  `"comline.call@1"` the lockstep envelope, with a client and a server
  and one protocol per transport. Both ends must agree — the
  [handshake](../runtime/call-system.md) refuses a mismatch.

  Writing `@envelope` is off by default: a package allows it with the setting
  `annotations.envelope.allowed = true`, or sets every protocol's envelope at
  once with `wire.envelope`.

  The name is shorthand for a dictionary, which can say more about the
  envelope: `@envelope = { name = "jsonrpc@1", method_names = qualified }`.
  `method_names` is JSON-RPC's only setting: `bare` (the default) or
  `qualified`; see [JSON-RPC on a connection](#json-rpc-on-a-connection).
- **`@provider`** says which side implements the protocol: `Server` (the
  default), `Client` or `Multiple`. See
  [Calls in both directions](#calls-in-both-directions).
- **`@consumer`** is the other side, which follows from `@provider`. You don't
  need to write it, but if you do, it has to agree.
- **`@handshake`** picks what runs on a connection before the first call:
  `"comline.handshake@2"` (the default) checks they're compatible, and takes
  [parameters](../../reference/wire/handshakes/comline.handshake@2.md#parameters), as in
  `{ name = "comline.handshake@2", scope = package }`; `"comline.handshake@1"` checks that both
  ends share the schema, format and envelope; `"none"` sends and checks nothing.
  Without it, the protocol takes the package's `wire.handshake` from `config.idp`,
  else `comline.handshake@2`, or `comline.handshake@1` in a package whose protocols aren't all on
  `comline.call@3` ([Handshakes](../../reference/wire/handshakes/index.md)).
- **`@unverified`** says why a protocol gives up a guarantee Comline would
  otherwise give its peers. It's required where one is given up, as with
  `@handshake = "none"`; see [Giving up a guarantee](#giving-up-a-guarantee).

## Calls in both directions

By default the side that dialled calls and the side that accepted answers. A
protocol the client implements turns that round: the server calls it, to push
a message or to ask the client something mid-request.

```ids linenums="1"
protocol Chat {
    function send(text: char[max 1024]) -> u64;
}

@provider = Client
protocol Events {
    function message(text: char[max 1024]) -> bool;
    function ping();
}
```

```mermaid
flowchart LR
    C["client<br/>(dialled)"] -->|"Chat.send"| S["server<br/>(accepted)"]
    S -->|"Events.message, Events.ping"| C
```

- **`@provider = Client`**: the client implements it and the server calls it.
  **`@provider = Multiple`**: both sides implement it and either can call.

- **The envelope has to tell requests from replies,** since both ends now send
  both. The default, `comline.call@3`, does, as do `comline.call@2` and
  [JSON-RPC](#json-rpc-on-a-connection). The lockstep `comline.call@1` can't, so a
  `Client` or `Multiple` protocol on it is a build error
  (`validation::reverse-calls-need-envelope`).

- **`@consumer` that disagrees with `@provider`** is a build error
  (`validation::provider-consumer-mismatch`).

Every protocol on `comline.call@3` or `comline.call@2` — all of them, unless they
pick another envelope — runs on a **connection** instead of a client and a
server:

- **One connection carries all of them.** Each side provides the protocols it
  implements and calls the others. The generated package `serve` takes one
  implementation per protocol and serves them all.
- **Calls can nest.** A handler receives the peer that called it, so it can
  call back before it answers. While a side waits for a reply, it keeps
  serving the peer's requests.
- **Each protocol has a number on the wire:** on `comline.call@3`, its
  [wire number](../../reference/versioning.md#number), kept across versions;
  on `comline.call@2`, its position among the package's protocols, in schema
  order.
- **A connection keeps typed data of its own** (a session, a user id) that
  every handler on it can reach.

How this looks in code: [Rust](../../languages/rust/connections.md),
[TypeScript](../../languages/typescript/connections.md).


### JSON-RPC on a connection

JSON-RPC carries calls both ways too: a message with a `method` is a request,
any other is a reply.

```ids linenums="1"
@envelope = "jsonrpc@1"
protocol Chat {
    function send(text: char[max 1024]) -> u64;
}

@provider = Client
@envelope = { name = "jsonrpc@1", method_names = qualified }
protocol Events {
    function message(text: char[max 1024]) -> bool;
    function ping();
}
```

- **Once one JSON-RPC protocol is on a connection, they all are.** `Events`
  puts the package on a connection, so `Chat`, the server's API, shares it.
  A JSON-RPC message looks the same with or without one.

- **A call names its method, not a protocol number.** With `bare` names a
  call is `send`. With `qualified` it's `namespace.Protocol/function`
  (`chat.Events/message`). Each side looks a method up among the protocols
  it provides.

- **Bare names have to be unique on each side.** Two JSON-RPC protocols one
  side provides, both with a `send`, can't be told apart, and `comline package build`
  refuses them. Qualify either.

- **A one-way call is a JSON-RPC notification:** it has no `id`, and nothing
  is sent back.


## Giving up a guarantee

A protocol fronting a peer that can't take part in Comline's handshake (a
legacy service with no schema, say) can run none:

```ids linenums="1"
@handshake = "none"
@unverified = "the 2009 billing gateway has no schema; its version is pinned by contract"
protocol Billing {
    function charge(cents: u64) -> bool;
}
```

Nothing then checks that both ends agree on the schema or the wire, so the
protocol gives up **schema agreement** and **wire agreement**. Core works
that out; the schema only says *that* something is unverified and *why*:

- **The marker is required.** Giving a guarantee up without `@unverified` is a
  build error, and the reason can't be empty. A marker on a protocol that gives
  nothing up is a warning.
- **It's off by default,** like `@envelope`: a package allows it with
  `settings = { annotations = { unverified = { allowed = true } } }`.
- **Core freezes the set** with the reason. Build output and generated code
  name it ("`Billing` is unverified: schema agreement isn't established
  (handshake `none`)"), each guarantee under its own diagnostic code
  (`unverified::schema-agreement`, …) so an organisation can raise or quiet
  them.
- **Giving one up is a major change;** restoring one is minor. Restoring version
  honesty, by leaving `comline.handshake@2`'s `same_version_differs = warn`, is a patch.
- **Every consumer accepts it,** under the dependency in its own `config.idp`,
  pinned to the chains through which each guarantee is given up:

  ```idp
  dependencies = {
      billing = {
          path = "../billing"
          accept_unverified = {
              Billing = {
                  schema_agreement = [["@handshake = none"]]
                  wire_agreement = [["@handshake = none"]]
              }
          }
      }
  }
  ```

  Nobody writes this by hand: `comline deps add` shows what a new dependency gives
  up and asks before writing it, and `comline deps accept billing` (or
  `billing::Billing`) does the same for one already declared. In the editor,
  the dependency's entry in `config.idp` shows the error, with a quick fix
  that writes the set form, `Billing = ["schema_agreement", "wire_agreement"]`,
  naming what the protocol gives up; pinning to chains is what `comline deps accept`
  does. Until it's accepted, the build fails, printing the entry. The entry pinned to chains is
  a snapshot of the causes: if a later version of the dependency gives up
  through a new one, even of a guarantee already accepted, the build stops
  again until `comline deps accept` is run again. A guarantee accepted in the
  set form is accepted through any chain, so a new cause doesn't stop the build;
  `comline deps accept` rewrites a set as pins.

### Accepting what a dependency gives up

Take three packages: `c`'s protocol `Orders` takes an `Order` whose `blob` is an
`Upload` of `b`, whose `data` is a `Blob` of `a`, and `a`'s `Blob` is a `u8[]`
with no maximum. `c` marks `Orders` `@unverified`, and a package depending on
`c` has accepted that. Then `b`'s `Upload` gains a `thumb`, also a `Blob`.
`comline package check` stops, although `bounded_size` was accepted, because a new chain
reaches the cause; `comline deps accept` shows both chains and writes them:

```idp
$ comline package check
error validation failed:

dependency 'c':
protocol `Orders` of `c` now gives up bounded_size through a cause not accepted:
  `bounded_size` through a cause that was not accepted (1 already accepted):
    NEW  c::api::Order.blob → b::api::Upload.thumb → a::api::Blob
         `u8[]` has no maximum, in `a`: "legacy gateway, sized by the gateway"
  help: read it, then record it with `comline deps accept c::Orders`, which writes the chain into `accept_unverified` in config.idp

$ comline deps accept c --yes
• Checking c
warning c has 1 unverified protocol:
  Orders gives up bounded size: "orders carry uploads as they are"
    bounded_size: c::api::Order.blob → b::api::Upload.thumb → a::api::Blob  (new)
      `u8[]` has no maximum, in `a`: "legacy gateway, sized by the gateway"
    bounded_size: c::api::Order.blob → b::api::Upload.data → a::api::Blob
✓ Accepted Orders from c in config.idp

dependencies = {
    c = {
        path = "../c"
        accept_unverified = {
            Orders = {
                bounded_size = [
                    [c::api::Order.blob, b::api::Upload.data, a::api::Blob],
                    [c::api::Order.blob, b::api::Upload.thumb, a::api::Blob]
                ]
            }
        }
    }
}
```

Accepting is a choice you write down, so it is never silent: the command shows
each chain, the new ones first and marked, with the cause and the reason its
author gave, and on a terminal asks (default no). The
[manifest reference](../../reference/package/manifest.md#accepting-a-dependencys-unverified-protocols)
has what an entry can hold and how the build treats it: a pin whose chain is
gone is a warning, more than 256 chains for a protocol is refused (bound the
shared type or the field that holds it), a dependency whose source the build
can't see fails closed, and the older form, a list of guarantees such as
`Orders = ["bounded_size"]`, still works until `comline deps accept` rewrites
it as pins.

How a call travels between caller and implementation is the
[runtime](../runtime/index.md)'s job, over a pluggable
[call system](../runtime/call-system.md).
