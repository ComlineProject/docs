# Transports

Status: **draft** · [IPC and network transports](#ipc-and-network-transports),
[a transport per connection](#who-declares-and-why-both),
[transports proven by tests](#proving-a-transport) and
[handles refused where they can't be carried](#handles-need-a-transport-that-carries-them)
decided 2027-01-01 · Raised by [bounds on types, issue 13](type-bounds/max-only.md#issues-and-resolutions)
· Builds on [Connections](connections.md),
[Package wire defaults](package-wire-defaults.md) and the
[given-up guarantee marker](guarantee-marker/index.md)

**The question:** transports have limits of their own: a largest message, and
whether they lose, reorder or duplicate what they carry. Should a schema and a
consumer declare the transport they use, so those limits are checked before
anything runs, and if so, without making Comline harder to use?

Where things stand:

- **Rust** has a `Transport` trait that sends and receives whole frames. Its
  `max_frame()` (16 MiB by default) is checked against each outgoing frame
  before a request id is spent, so an oversized call fails alone, and a reply
  over it is answered with a fault. `InMemory` and `Tcp` (a `u32` length
  prefix) ship.
- **TypeScript** ships only an in-memory pair.
- **Configuration never names a transport.** `config.idp` states the format
  and envelope (`wire = { format, envelope }`); the transport is chosen in host
  code, so no check can know its limits.
- **Nothing fails silently today.** An oversized frame is refused at run time,
  and a lost reply ends in a timeout. The failures are loud, but late.
- **With every value bounded** ([issue 6](type-bounds/max-only.md#issues-and-resolutions)),
  each message has a worst-case size per format, so a transport's limit can be
  checked before run time.

!!! note "Platforms replaces the part about size"
    [Platforms](platforms.md), accepted on 2026-12-23, decides how a package
    states the largest message it has to fit, and how losing that is accepted.
    It replaces what this page says about size: the `max_message` a declaration
    carries, [each side's limit](#each-sides-limit) and
    [the budget](#a-budget-not-discovery). Boundaries, loss, order, duplicates,
    handles and what an envelope needs stay here.

## Proposal

### Optional: promised only where declared

Declaring a transport adds a new promise, **transport fit:** every call the
schema allows can be carried by the declared transport. It moves today's
run-time failures to build time.

- **Declaring is optional.** With no transport declared, nothing changes from
  today, and no give-up is needed: the schema never claimed transport fit.
- **Once declared, it's checked,** and a failure is an error unless given up
  with `@unverified = "reason"`, for example when the application splits large
  messages itself. A [handle](#handles-need-a-transport-that-carries-them) the
  transport can't carry is always an error.
- **Required for a protocol that sends handles** ([IPC](ipc.md#handles)): only
  some transports carry them, so a connection with such a protocol must declare
  one.

This differs from validators, which are enforced by default
([issue 8](type-bounds/max-only.md#issues-and-resolutions)): a validator is a
rule the schema states, so switching it off breaks something the schema says.
A transport says nothing until someone declares it.

### Transport profiles

Each transport is a profile with stated facts, like the existing format and
envelope profiles:

| Profile | Boundaries | Delivery | Order | Duplicates | Largest message |
|---|---|---|---|---|---|
| `tcp@1` | a stream, `u32` length prefix | reliable | ordered | never | `max_frame` |
| `udp@1` | messages | may lose | may reorder | possible | about 65,507 B on IPv4; a declared budget in practice (below) |
| `websocket@1` | messages | reliable | ordered | never | set by the server or library |
| `http@1` | request and response | reliable | per request | never | body limits |
| `in-process` | messages | reliable | ordered | never | configured |

`in-process` is the runtimes' `InMemory`. It isn't called `memory`, because that's
a [handle type](ipc.md#h2-a-type-per-kind).

[IPC](ipc.md#ipc-transports) adds the profiles for processes on one machine, and
three facts that every profile states: which handles it carries, what the OS
reports about the peer, and whether it reports the peer's exit.

Later ones (QUIC, browser `postMessage`, serial, Bluetooth LE at as little as
20 bytes) follow the same shape. A third-party transport (`com.acme.serial@1`)
[proves its facts with tests](#proving-a-transport), or gives up its conformance
with `@unverified`, as a third-party format does.

### IPC and network transports

**Decided 2027-01-01:** two words for how far a transport reaches. What separates
them is whether the other end can be on another machine.

| Term | Reaches | Examples |
|---|---|---|
| **IPC transport** | only processes on the same machine | Unix sockets, pipes, a shared-memory ring, a browser's `postMessage` |
| **network transport** | other machines, and also the same one, as TCP does on loopback | TCP, UDP, WebSocket, HTTP |

`in-process` is neither, since both of its ends are in one process.

**The words are for documentation and messages. The compiler checks the facts.**
`pipe@1` is an IPC transport, and still carries no handles.

Words that were turned down:

- **local:** TCP on loopback is local too.
- **OS transport:** TCP also goes through the OS, and `postMessage` is IPC without
  being the OS's.
- **remote:** it's a handle type, [`remote Orders`](ipc.md#h2-a-type-per-kind).

### Handles need a transport that carries them

**Decided 2027-01-01:** a protocol that uses a [handle](ipc.md#handles) can only be
on a connection whose transport carries that kind of handle. Each
[set](named-connections/index.md) a protocol is in is checked on its own.

| The connection's transport | Result |
|---|---|
| `unix-stream@1`, `in-process` | allowed |
| `tcp@1` | error |
| `pipe@1` | error: it stays on one machine, but carries no handles |
| none declared | error: the connection has to declare one |
| `unix-stream@1`, but `tcp@1` in the consumer's `comline.toml` | error in the consumer's project |

```text
error: `memory` can't be sent over `tcp@1`
  ...
  `Camera` is in the set `public`, which runs over `tcp@1`: a network transport,
  which carries no handles
  Help: take `Camera` out of `public`, or give `public` a transport that carries
  `memory`, such as `unix-stream@1`
```

- **It can't be given up,** unlike a message that's too large. An application can
  split a message itself, but nothing it does makes a handle work over TCP.
- **It's found while the schema is written:** in the editor, `check` and `build`.
  A consumer's own choice is checked before any code is generated.
- **`in-process` carries every kind.** Its queues hold a frame's handles beside its
  bytes, so a test can check their kinds and who owns them without a socket.
  Passing one between processes still needs a test over a real one.

### Proving a transport

**Decided 2027-01-01:** a third-party transport proves its facts with tests, as
formats, envelopes and handshakes do with
[vectors](../developer/extending/wire.md#3-writing-vectors). Vectors compare bytes. A
transport doesn't change any, so it's proven by what it does:

| What its profile states | What a test shows |
|---|---|
| Boundaries | each frame arrives whole |
| Order and duplicates | frames arrive in the order sent, and at most once |
| Largest message | a frame over it is refused, and the next one still goes through |
| Peer death | the other end fails once its peer is gone, instead of waiting |
| Handles | each kind arrives as that kind, and those in a refused message are closed |

- **The build checks that the tests exist and cover the profile,** as it does for
  vectors. Running them is up to the author, with `comline conformance`.
- **Without tests, a transport gives up its conformance,** with a reason that each
  consumer accepts.
- **Handles are stricter:** a transport with no tests for them carries none as far
  as the compiler is concerned, and that can't be given up.
- **A claim that's still wrong fails on arrival,** where the receiver checks
  [each handle's kind](ipc.md#h2-a-type-per-kind).

### What envelopes need

Each envelope states what it needs from a transport, and core checks the
envelope's needs against the transport's facts. Proposed, to be confirmed in
each envelope's specification:

| Envelope | Needs |
|---|---|
| `comline.call@1` (lockstep) | reliable delivery; one call at a time, so order follows |
| `comline.call@2` | reliable delivery. Not ordered delivery: a host that waits in order needs a reply to answer its innermost waiting call, but a reply is only sent after the frames it depends on, so reordering can't break that. Reordering only changes the order independent requests, such as one-way calls, are handled in |
| `jsonrpc@1` | message boundaries, or a length prefix; reliable delivery |
| Packet envelopes ([packet dispatch](packet-dispatch/index.md)) | stated per envelope; a packet envelope may provide its own reliability |

### Who declares, and why both

| Who | Where | Why |
|---|---|---|
| **The schema's author** | `config.idp` | a protocol is designed for a medium: a UDP game protocol or a Bluetooth LE sensor protocol has sizes and loss tolerance as design constraints. Declaring them checks the schema while it's written, and tells every consumer what it was built for |
| **The consumer** | `comline.toml` | the real deployment: TCP rather than the UDP it was designed for, or a proxy with a 1 MiB limit. The checks use what's actually used, and the consumer's choice is checked against what the author designed for |

Either alone falls short: the author can't know the deployment, and a consumer
alone could find a schema unusable on its intended medium only at deployment.

Illustrative only; the keys aren't settled:

```ids
// config.idp: what the package's connection is designed for
wire = { format = "comline.packed@1", envelope = "comline.call@2", transport = "udp@1" }
```

```toml
# comline.toml: what this consumer actually uses
[transport]
name = "udp@1"
max_message = 1200
```

**Declared per connection** (decided 2027-01-01). A package with one connection
states its transport in `wire`. One with [sets](named-connections/index.md) states
each set's in the `connections` table, beside the set's other wire entries, and a
set that states none has the package's:

```text
// config.idp
connections = {
    local  = { wire = { transport = "unix-stream@1" } }
    public = { wire = { transport = "tcp@1" } }
}
```

```ids
@connection = local
protocol Camera {
    function buffers() -> memory(read)[max 33554432];
}

@connection = [local, public]
protocol Status {
    function uptime() -> u64;
}
```

- **A protocol never names a transport.** It can be in several sets, so it can't
  settle one.
- **A protocol that runs over two transports is in two sets,** such as one for Unix
  sockets and one for Windows named pipes.
- **Each set is served on its own.** It already generates a module of its own, so
  `local_connection::serve` takes the Unix socket, and `public_connection::serve`
  the TCP stream.

### Each side's limit

A request must fit the client's sending limit and the server's receiving limit;
a reply, the reverse.

- **Now:** each side checks its own limit, since limits aren't exchanged.
- **Later:** a handshake version exchanges them, so both sides are checked when
  connecting. A `comline.handshake@2` handshake is already under discussion
  ([runtime#67](https://github.com/ComlineProject/runtime/issues/67)).

### A budget, not discovery

A path's MTU can change while a connection runs.

- **A declared budget** is a fixed size, such as 1200 bytes, which QUIC also
  assumes every path carries. What's checked at build holds at run time.
- **Discovery** finds the real MTU while running; it can fall mid-connection,
  making a message that was valid when connecting undeliverable.

So the budget is declared, and discovery may only ever **raise** what's used
above it, never lower the promise.

### Loss, reordering and duplicates

In scope, through the facts above:

- **Loss** means timeouts, and a call happens at most once. Retrying risks
  running a call twice. What loss does to each return form (one-way, quiet,
  acknowledged) is in [Return forms](return-forms.md#what-each-transport-changes).
- **Duplicates** are filtered by request id, by the envelope or the core.
- **Over an unreliable transport,** reliability comes from the envelope
  (acknowledgements, as a packet envelope might provide) or from the transport
  (as QUIC does). Core checks that one of them provides it, or that it's given
  up.

### At run time

Generated code passes the declared transport and each protocol's worst-case
message size to the connection. The shared runtime core compares them with the
real transport's `max_frame()` when the connection is set up, and refuses a
mismatch unless it's given up.

### Language server

Hover shows the fit, resolved from the schemas, `config.idp` and the consumer's
configuration: "fits `udp@1` (1200 B): worst case 980 B", or which call
doesn't fit and by how much.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Declaring a transport is mandatory | requires a declaration everywhere, even where nothing is claimed; restrictive for no guarantee gained |
| Only the consumer declares | a schema can be unusable on its intended medium, found only at deployment |
| Only the author declares | can't see the deployment: a different transport, or a proxy's limit |
| One transport for the whole package | a single handle would rule out TCP for every protocol in the package |
| A transport on each protocol (`@transport`) | a protocol can be in several sets, whose transports differ |
| A list of transports for one connection | a connection runs over one. A protocol that needs two is in two sets |
| Discovering MTU instead of a budget | a promise checked at build could stop holding mid-connection |

## Open

- **The keys:** how `config.idp` and `comline.toml` spell a declaration, and how a
  consumer states one for each set. ~~Per protocol or per package~~: decided, per
  connection ([above](#who-declares-and-why-both)).
- **The form of a transport's tests:** `comline conformance` sends an implementation
  bytes to encode and decode, so transports need operations of their own.
- **Profile names and versions:** which profiles are official, and their facts.
- **Each envelope's needs:** confirmed in each envelope's specification.
- **Reliability over unreliable transports:** whether Comline provides a
  envelope with acknowledgements, or requires a reliable transport.
- **Retries:** whether calls can be marked safe to repeat, so an envelope may
  retry them.
- **Streams** ([an open design](https://github.com/ComlineProject/docs/issues/98)):
  how a stream relates to a transport's largest message.
