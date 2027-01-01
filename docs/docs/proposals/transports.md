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
| `in_process@1` | messages | reliable | ordered | never | configured |

`in_process@1` is the runtimes' `InMemory`. It isn't called `memory`, because that's
a [handle type](ipc.md#h2-a-type-per-kind). Names use underscores, as the names of
sets and annotations do.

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

`in_process@1` is neither, since both of its ends are in one process.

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
| `unix_stream@1`, `in_process@1` | allowed |
| `tcp@1` | error |
| `pipe@1` | error: it stays on one machine, but carries no handles |
| none declared | error: the connection has to declare one |
| `unix_stream@1`, but `tcp@1` in the consumer's `comline.toml` | error in the consumer's project |

```text
error: `memory` can't be sent over `tcp@1`
  ...
  `Camera` is in the set `public`, which runs over `tcp@1`: a network transport,
  which carries no handles
  Help: take `Camera` out of `public`, or give `public` a transport that carries
  `memory`, such as `unix_stream@1`
```

- **It can't be given up,** unlike a message that's too large. An application can
  split a message itself, but nothing it does makes a handle work over TCP.
- **It's found while the schema is written:** in the editor, `check` and `build`.
  A consumer's own choice is checked before any code is generated.
- **`in_process@1` carries every kind.** Its queues hold a frame's handles beside its
  bytes, so a test can check their kinds and who owns them without a socket.
  Passing one between processes still needs a test over a real one.

### Where a transport can run

**Decided 2027-01-01:** a profile states what it needs from the
[target](targets.md), which is what the generated code runs on, as a generator's
[features](targets.md#what-a-feature-needs) do.

| Profile | Needs |
|---|---|
| `unix_stream@1` | an OS with Unix sockets, such as Linux or macOS |
| `windows_pipe@1` | Windows |
| `postmessage@1` | a browser, or another runtime that has it |
| a serial port | nothing: a chip with no OS has one too |

A consumer names its target in `comline.toml`, and one that can't run the transport
is an error:

```text
error: `unix_stream@1` can't run on `thumbv6m-none-eabi`
  it needs an OS with Unix sockets, and this target has no OS
```

- **With several of each,** every target needs a transport it can use, and every
  transport a target it can run on. A consumer on
  [Linux and Windows](targets.md#several-targets) can list `unix_stream@1` and
  `windows_pipe@1`.
- **With no target named,** nothing is compared, and `comline` says so. It doesn't
  assume the machine it runs on: code for a chip is generated on a PC.
- **Handles need no rule of their own here.** With no OS there are no processes to
  pass them between, so a transport for such a chip carries none.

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
| Handles | each kind arrives as that kind, and those in a refused message are closed. What one end writes to a `memory` region after sending it shows at the other, so it's shared and not copied |

A fact that promises nothing, such as *may lose*, needs no test.

**Comline writes the tests, not the transport's author** (decided 2027-01-01). Each
format has bytes of its own, so its author has to write its vectors. But *ordered*
means the same for every transport, so the runner picks the tests from the facts the
profile states. The author writes only a small program that sends and receives.

`comline conformance` starts two copies of that program, and tells each what to do
over the [ops protocol](../reference/conformance/wire.md#the-ops-protocol), which
gains operations for it. Illustrative:

```text
to A: {"op": "transport_listen"}                                -> {"address": "/tmp/t.sock"}
to B: {"op": "transport_connect", "address": "/tmp/t.sock"}
to A: {"op": "transport_send", "bytes": "0102", "handles": [{"memory": "cafe"}]}
to B: {"op": "transport_recv"}                                  -> {"bytes": "0102", "handles": [{"memory": "cafe"}]}
```

- **They are real processes,** so handles really cross from one to the other, and the
  runner can kill one to see that the other notices.
- **A chip with no OS can be tested too.** What the runner starts is then an emulator,
  or a program on the PC that passes the operations on to a board. The runtime's own
  conformance already runs on emulated chips.
- **A test can catch a lost frame, but not prove that none will ever be lost.**

!!! note "The test operations aren't designed in full yet"
    The ones above only show the idea. They're settled while `unix_stream@1` is
    built, the first step of [IPC's order of work](ipc.md#order-of-work), since it's
    the first transport to need them all: handles, a process that's killed, and a
    frame over the limit. Until then, no third-party transport can be proven.

**The proof is a report** (decided 2027-01-01). The runner writes it beside the
profile, `profiles/serial.report.json`, and the package ships it. The build checks
that it's for that profile, and that it covers every fact. With vectors, the build
never learns whether anyone ran them.

- **Without a report, a transport gives up its conformance,** with a reason that each
  consumer accepts.
- **Handles are stricter:** a transport whose report doesn't cover them carries none
  as far as the compiler is concerned, and that can't be given up.
- **A claim that's still wrong fails on arrival,** where the receiver checks
  [each handle's kind](ipc.md#h2-a-type-per-kind).
- **Comline's own transports** are proven by the same tests.
- **The report names each target the tests ran on** (decided 2027-01-01). A transport
  can behave differently on another one, so its author runs the tests on each, and the
  report holds them all. A consumer whose target isn't covered gets a warning:

    | The consumer's target | It's covered by a report from |
    |---|---|
    | states an OS | any target with the same OS |
    | has none, or doesn't say | the same target only |

    With no OS, the transport talks to the chip itself, so even the same target isn't
    full proof: two boards with it can have different serial hardware.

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

The keys, decided 2027-01-01:

```text
// config.idp: what the package's connection is designed for
transport = udp@1
```

```toml
# comline.toml: what this consumer actually uses
[[generate.output]]
language = "rust"
transport = "tcp@1"
```

`[[generate.output]]` is today's `[[generate.target]]`, which
[Targets](targets.md#names-that-change) renames.

**Beside `wire`, not in it.** `wire` holds what both ends have to agree on, and
changing its format or envelope is a major change. The other end never learns which
transport this one declared. The name has no quotes, as
[core#458](https://github.com/ComlineProject/core/issues/458) decides for every wire
name. A third-party transport is declared as an envelope is, under `wire.declares`,
with `kind = transport`.

**Declared per connection** (decided 2027-01-01). With
[sets](named-connections/index.md), each set can state its own in the `connections`
table, and a set that states none has the package's:

```text
// config.idp
transport = tcp@1

connections = {
    local = { transport = unix_stream@1 }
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
- **Each set is served on its own.** It already generates a module of its own, so
  `local_connection::serve` takes the Unix socket, and `public_connection::serve`
  the TCP stream.

**A consumer says something only where it differs,** in the same shape:

```toml
# comline.toml
[[generate.output]]
language = "rust"

[generate.output.connections.public]
transport = ["tcp@1", "websocket@1"]
```

- **Another transport is fine when it carries what the set uses.** A consumer on
  Windows states `windows_pipe@1` for `local`, and the author needs no second set
  for it.
- **It can be a list.** Each connection runs over one transport, but a server can
  accept the same set over several. Each one has to carry what the set uses, and
  [run somewhere](#where-a-transport-can-run).

### Changing a transport

**Decided 2027-01-01:** when a new version declares another transport, the facts of
the two are compared, for the package's connection and for each set's.

| The new transport | Change | Example |
|---|---|---|
| promises all that the old one did | minor | `tcp@1` to `unix_stream@1`, which adds handles and who the peer is |
| promises less in any fact | major | `unix_stream@1` to `tcp@1`, which carries no handles; `tcp@1` to `udp@1`, which may lose frames |

- **Minor, because both ends still understand each other.** The frames are the same,
  and neither end learns which transport the other declared. The application still
  has to connect both over the same one.
- **Major, because code can rely on a fact that the schema doesn't show,** such as the
  order of one-way calls, or who the peer is.
- **Two facts aren't compared here.** Frames arrive whole whether the transport is a
  stream or has messages, and the largest message follows
  [Platforms](platforms.md).
- **Nor is where it can run.** A consumer whose target can't run the new one states
  another that carries what the connection uses, as a raised
  [language version](platforms.md#languages) only asks for a newer toolchain.
- **Declaring none promises nothing,** so a first declaration is minor, and removing
  one is major.
- **No protocol's [line](../reference/versioning.md#line) moves,** since nothing on the
  wire changed.
- **A consumer's own choice** isn't part of the package's version.

Each version has to record these facts, for its sets too. Today a stored version
doesn't record its sets
([core#302](https://github.com/ComlineProject/core/issues/302)).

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
| `transport` inside `wire` | `wire` is what both ends agree on, and the other end never learns the transport |
| A list of transports in `config.idp` | the author states the one a connection is designed for. A consumer that uses others lists them, and each is checked |
| Tests written by each transport's author | a fact means the same for every transport, so they would all write the same tests |
| Discovering MTU instead of a budget | a promise checked at build could stop holding mid-connection |

## Open

- ~~**The keys**~~: decided, `transport` beside `wire`, per connection
  ([above](#who-declares-and-why-both)).
- ~~**Changing a transport**~~: decided, the two transports' facts are compared
  ([above](#changing-a-transport)).
- **The operations for testing a transport,** in full: designed with `unix_stream@1`
  ([above](#proving-a-transport)).
- **Profile names and versions:** which profiles are official, and their facts.
- **Each envelope's needs:** confirmed in each envelope's specification.
- **Reliability over unreliable transports:** whether Comline provides a
  envelope with acknowledgements, or requires a reliable transport.
- **Retries:** whether calls can be marked safe to repeat, so an envelope may
  retry them.
- **Streams** ([an open design](https://github.com/ComlineProject/docs/issues/98)):
  how a stream relates to a transport's largest message.
