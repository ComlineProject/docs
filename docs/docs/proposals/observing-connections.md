# Observing connections

Status: **under discussion** (2026-12-17) · tracked in
[runtime#156](https://github.com/ComlineProject/runtime/issues/156) · nothing
built yet · Builds on
[Connections](connections.md#per-connection-state-and-interceptors),
[Secure channels](secure-channels.md) and
[Playground simulation](../design/playground-simulation.md)

**The question:** Comline has no way to see what a connection is doing: which
frames crossed it, which layer produced them, what they meant, and how long
each step took. What should the runtime report, to whom, at what cost, and how
does anyone look at it?

## Where things stand

- **The runtimes report nothing.** Neither the Rust nor the TypeScript runtime
  has events, logging or hooks at any layer. `Server::serve_one` says so in its
  docs: "this runtime doesn't log". A reply too large to send is replaced by a
  fault, and nothing on the providing side hears about it.
- **The simulator watches from outside.** Its frame tap
  (`simulator/src/frame.rs`) records the bytes each connection carries and
  guesses what they are from their shape: a fixed length and the `CO` magic is a
  handshake, a `"method"` key is a JSON-RPC request. A binary `comline.call`
  request and reply can't be told apart from their bytes, so the engine patches
  the kind in where it knows. `framedecode.rs` then decodes each frame a second
  time for the inspector. The runtime knew all of it already.
- **Interceptors were planned for part of this.**
  [Connections](connections.md#per-connection-state-and-interceptors) puts
  "traffic inspection, byte counts, logging" and "metrics, tracing" among the
  uses of interceptors, which aren't built
  ([runtime#19](https://github.com/ComlineProject/runtime/issues/19)).
- **The [observatory](https://comlineproject.github.io/observatory/) answers a
  different question.** It shows benchmark, fuzzing and conformance results over
  time, not the traffic of a running connection.

## Who it's for

All three of these, from one mechanism:

| | Wants | Costs it can bear |
|---|---|---|
| **Learners** (playground, tutorial) | every frame, every layer, decoded with the schema's names, on a timeline | anything: it's a simulation |
| **Developers debugging** | the calls of one process, their payloads, where time went, why a call failed | a debug build or a flag |
| **Production** | counts, latencies and failures, exported to the tools already in use (OpenTelemetry) | close to nothing, and never the payloads by accident |

Each wants a different depth, so the runtime offers depth in
[tiers](#three-tiers) and the observer picks one at compile time.

## Observers, not interceptors

An interceptor and an observer both sit on a connection's path. They differ in
what they may do:

| | Interceptor | Observer |
|---|---|---|
| **Can change what happens** | yes: pass a call on, reject it, delay it | no: it only reads |
| **Sees** | frames and decoded calls, after the handshake | everything, the handshake included, at every layer |
| **Cost when absent** | a layer in the stack | none: compiled away |
| **Typical use** | auth checks, rate limits | logs, metrics, traces, the playground's inspector |

This page takes over the passive uses Connections listed for interceptors:
inspection, byte counts, logging, metrics and tracing. Interceptors keep the
uses that change the outcome. Keeping the two apart means a read-only consumer
can never alter the wire, and it costs nothing when nobody is watching.

## The observer

### The trait

```rust
pub trait Observer {
    /// `false` compiles every hook away; `()` sets it.
    const EVENTS: bool = true;
    /// Only an observer that sets this is handed frame bytes and params.
    const PAYLOAD: bool = false;

    fn observe(&mut self, event: &Observation<'_>);
}

impl Observer for () {
    const EVENTS: bool = false;
    fn observe(&mut self, _: &Observation<'_>) {}
}
```

- **It's a generic parameter, defaulting to `()`.** `Connection`, `Server` and
  `Client` take an `O: Observer = ()`. Every hook sits behind `if O::EVENTS`, so
  a connection without an observer compiles to what it does today. The
  [FFI bench gate](#rollout) is the check that it really does.
- **`no_std` and allocation-free.** An `Observation` borrows from the runtime's
  own buffers. An observer that keeps anything copies it.
- **The name avoids `connection::Event`,** which is already what `State` turns
  a received frame into.

### No clock in the runtime

The runtime never reads the time for an observer. Observations arrive in the
order things happen, and **the observer timestamps each one as it arrives**:

- a native observer reads `Instant`;
- the simulator reads its virtual clock, so a trace from a simulation has
  simulated times without the runtime knowing;
- a `no_std` target uses whatever timer it has, or none.

A duration is a pair of observations: encoding started and finished, a call
sent and its reply received.

### Where observations come from

```text
format  →  envelope  →  connection State  →  handshake  →  transport  →  [security layers]
encode/decode          calls, replies       steps, result   frames         below or above TLS
```

| Layer | Where the hook goes | Observations |
|---|---|---|
| **Transport** | a wrapper, `Observed<T, O>`, around any `Transport` / `AsyncTransport` | a frame sent or received: direction, length, the bytes with `PAYLOAD` |
| **Handshake** | the handshake drivers, for any `Handshake` / `AsyncHandshake` | each step: hello sent or received, protocols offered and numbered, accepted or refused with the reason, deadline passed |
| **Connection** | `connection::State`, which both the blocking and the async driver share | call started (connection id, request id, protocol number, call), reply received or sent with its outcome, call abandoned or timed out |
| **Lockstep** | `Server` and `Client`, which don't use `State` | the same call observations |
| **Format** | around `WireFormat` encode and decode in the drivers | started, finished, size; the params bytes with `PAYLOAD` |
| **Silent failures** | where the runtime quietly recovers today | a reply over the frame limit sent as a fault, an unknown call answered with a fault, a frame that didn't decode |

The transport wrapper needs nothing from the transport: frames are already
whole at the `Transport` boundary. That keeps the finest level at frame
boundaries ([below](#three-tiers)).

### Correlation

Every observation carries what's needed to line the layers up afterwards:

- the **connection id** the runtime already assigns;
- the **request id** and **protocol number** for anything about a call;
- **where in the stack** it was seen. With
  [security layers](secure-channels.md#the-layer-stack), an `Observed` below TLS
  sees ciphertext and one above sees plaintext. The observation says which, from
  the layer stack, instead of the observer having to know where it was put.

## Three tiers

| Tier | What | For | How |
|---|---|---|---|
| **Counters** | bytes in and out, calls, errors, faults, refusals, latency histograms | production, always on | an observer that counts and ignores the rest |
| **Events** | frame boundaries, handshake steps, call start and end, encode and decode timings | debugging, traces, the playground | an observer with `EVENTS` |
| **Payload** | frame bytes and params | debugging, the playground | an observer with `PAYLOAD` too |

- **Counters aren't a runtime feature.** They're an observer that keeps counts.
  The runtime only decides, at compile time, whether to call observers at all
  and whether to hand them payloads.
- **Frame boundaries are the finest level.** There's no observation per read
  from a socket. That would be noise, and a cost on the hottest path, for almost
  nothing a frame-level observation doesn't already show.
- **What each tier really costs is measured, not guessed.** A
  [prototype](#rollout) runs each tier against the bench gate before the shape is
  fixed.

## Payloads and secure channels

An observer is code the application chose to run in its own process. It could
already see everything the application sees, so the risk isn't a hostile
observer. **The risk is a leak by accident:** an exporter that ships payloads to
a collector in production because nobody switched it off.

- **Metadata and payload are split.** Metadata is sizes, timings, ids, outcomes
  and handshake steps. Payload is frame bytes and params. An observer gets
  payload only if it sets `PAYLOAD`, so a metadata-only observer is never handed
  the bytes at all.
- **Exporters ship metadata by default.** An exporter that can ship payloads
  needs them switched on in its own configuration.
- **`require_confidential` doesn't block observers.**
  [Requiring a secure channel](secure-channels.md#requiring-a-secure-channel) is
  a promise about the wire: nobody on the path can read the traffic. An
  in-process observer isn't on the path. Stretching the promise to cover code
  the application runs would make it mean two things.
- **Below TLS, observers still help.** Ciphertext sizes and timings show
  latency, throughput and frame limits without exposing anything.

## The trace format: `comline.trace@1`

To keep a trace (from a test, a bug report, a production incident), the
observations need a form any runtime writes and any tool reads. `comline.trace@1`
is that form, specified in docs, like Comline's other `comline.*` entries:

- **A header** with the trace format's version, the runtime and its version,
  and each connection's handshake facts: the IR hash, format and envelope, and
  the protocols and their numbers.
- **One record per observation,** with its timestamp, the fields above, and the
  payload when it was captured.
- **No schema inside.** The IR hash names the schema. A tool decodes payloads
  with the IR it fetches for that hash, so a trace stays small, and a trace
  taken before an [IR migration](ir-migrations/index.md) can still be read
  against the IR it was taken with.

A `Recorder` observer writes it.

### Exporters

From a trace, or live from an observer:

| Exporter | Shows | Notes |
|---|---|---|
| **Chrome trace / Perfetto JSON** | a timeline: a track per connection, a slice per call, nested slices per layer | the cheapest win; the Perfetto UI opens it in a browser |
| **OpenTelemetry** | a span per call, child spans per layer, counters as metrics | for production; metadata only by default |
| **pcapng** | frames, with observations as packet comments | for tools that read captures |
| **`tracing`** | observations as `tracing` events and spans | an adapter, so `tracing` users get it without the runtime depending on it |

## Seeing it

- **The playground and the simulator** use the runtime's own observations
  instead of guessing. `classify` goes, and the inspector gains:
  - a **layer tree** per frame: transport frame, then envelope, then the
    decoded call with the schema's names;
  - a **sequence diagram** of the calls between nodes;
  - a **waterfall** per call: encode, send, wait, decode, dispatch.
- **The CLI** reads traces: `comline trace view` decodes one with the schema
  for its IR hash, and `comline trace export` converts it for the exporters
  above. Following a running process live comes later.
- **The observatory** stays a site of results over time. Benchmarks can report
  where time went per layer (format, envelope, transport) instead of one total,
  from the same observations.
- **Wireshark is deferred.** It earns its place where nobody can add an observer
  to the process: a third-party peer, a production box. Until a trace format
  exists, `comline trace view` over a pcapng may cover the same need. If it
  doesn't, the shape is one generic dissector that reads the IR and picks the
  schema by IR hash, not a dissector generated per schema.

## Other languages and the FFI

- **TypeScript** gets the same observer: the same observations, the same tiers,
  the same trace format. Its tiers are runtime checks, since there's no
  compile-time removal, but an absent observer still costs only a branch.
- **The FFI** is [open](#open). A callback per observation crosses the boundary
  on every frame.

## Rollout

| Step | Where | Changes the wire |
|---|---|---|
| Prototype: `Observer`, `Observed<T, O>`, hooks in the blocking `Connection`, `Server` and `Client`, a counting and a recording observer in tests; each tier's cost against the bench gate | runtime | no |
| The same in the async driver (through `State`) and the handshake drivers | runtime | no |
| `comline.trace@1` specified | docs | no |
| `Recorder` and the Perfetto exporter | runtime | no |
| The simulator on the runtime's observations; `classify` removed | simulator | no |
| Layer tree, sequence diagram and waterfall | playground | no |
| `comline trace view` / `export` | cli | no |
| OpenTelemetry and `tracing` exporters | runtime | no |
| The observer in the TypeScript runtime | comline-typescript | no |
| Per-layer benchmark breakdowns | runtime, observatory | no |
| Guide: observing a connection | docs | no |

Nothing here changes the wire.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Observing as interceptors | an interceptor can change the outcome and is a layer in the stack; a read-only, compiled-away hook is safer and cheaper |
| `tracing` as the primitive | not available everywhere the runtime is (`no_std`, the FFI, the simulator's clock); an adapter gives `tracing` users the same |
| The runtime reads the clock | needs `std` for `Instant`, and the simulator would have to override it; the observer timestamping costs nothing |
| Counters as a runtime tier | they're just an observer; the runtime only needs to know whether to call observers and whether to hand them payloads |
| An observation per socket read | noise and hot-path cost for little a frame boundary doesn't show |
| `require_confidential` refusing payload observers | it's a promise about the wire; an in-process observer isn't on it |
| Emitting OpenTelemetry from the runtime | ties every user to one ecosystem; an exporter is optional |
| A Wireshark dissector generated per schema | another generator to keep up for what one IR-driven dissector does |
| The schema inside every trace | the IR hash names it; tools fetch the IR, as everywhere else |

## Open

- **The trace format's encoding.** JSON Lines reads anywhere (the browser, the
  CLI, a text editor); a binary form is smaller and faster to write. Possibly
  both, with one data model.
- **Sampling** for production: all calls, one in N, or only failed ones.
- **The FFI shape:** a callback per observation, a ring buffer the host drains,
  or counters only.
- **Which observers ship,** and in which crate: in `runtime` behind a feature,
  or in `runtime-std-extra`.
- **Decoding payloads by name.** The runtime hands over params as bytes. Turning
  them into named values needs the IR, which the CLI and the simulator each
  have in a different form (the IR itself, and the `Shape` projection). One
  shared decoder, or one per tool.
- **Live following** of a running process: a socket, a file, or an endpoint.
