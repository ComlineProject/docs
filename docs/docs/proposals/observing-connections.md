# Observing connections

Status: **accepted** (2026-12-20) · tracked in
[runtime#156](https://github.com/ComlineProject/runtime/issues/156) · built so far:
observers on every Rust connection, the recorder, and following a running process
with `comline trace run`, `watch` and `serve` ([what's left](#rollout)). The **as
built** notes say where it differs from what was accepted · Builds on
[Connections](connections.md#per-connection-state-and-interceptors),
[Secure channels](secure-channels.md) and
[Playground simulation](../design/playground-simulation.md)

**The question:** Comline has no way to see what a connection is doing: which
frames crossed it, which layer produced them, what they meant, and how long
each step took. What should the runtime report, to whom, at what cost, and how
does anyone look at it?

## Where things stood

*Before any of this was built.*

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
| **Production** | counts, latencies and failures, exported to the tools already in use (OpenTelemetry, Prometheus) | close to nothing, and never the payloads by accident |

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
    /// Only an observer that sets this is handed frame bytes.
    const PAYLOAD: bool = false;

    fn observe(&mut self, connection: ConnectionId, observation: &Observation<'_>);
}

impl Observer for () {
    const EVENTS: bool = false;
    fn observe(&mut self, _: ConnectionId, _: &Observation<'_>) {}
}
```

- **It's a generic parameter.** `Connection`, `Server` and `Client` take an
  `O: Observer`, which defaults to [one for debug
  builds](#on-by-default-where-its-cheap), and to `()` until that's built. Every
  hook sits behind `if O::EVENTS`, so a connection whose observer switches them off
  compiles to what it does without them. The
  [bench gate](#rollout), which covers the blocking drivers since
  [runtime#181](https://github.com/ComlineProject/runtime/pull/181), is the check
  that it really does.
- **It's set before the handshake.** `Connection::builder(..)` and
  `Client::builder(..)` take it with `observer(o)` and then run the handshake. A
  `Server` runs its handshake when it serves, so `observed(o)` is enough there.
  What a connection provides is built for the observer's type, so the observer
  can't be swapped later. A refused handshake leaves no connection to read it
  from: a caller that wants it back passes `&mut observer`.
- **Two can watch one connection.** *Added 2026-12-28, not built yet.* A pair
  `(A, B)` is an observer when both are, so a connection can be counted and
  followed. Each is handed what it asks for: frame bytes only reach the one with
  `PAYLOAD`.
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

A duration is a pair of observations: a call's encoding started and the call
sent, or the call sent and its reply received.

### Where observations come from

```text
format  →  envelope  →  connection      →  handshake      →  transport  →  [security layers]
encode                  calls, replies     steps, result     frames        below or above TLS
```

| Layer | Where the hook goes | Observations |
|---|---|---|
| **Transport** | the drivers, at every frame they send or receive | a frame sent or received: direction, length, the bytes with `PAYLOAD`; the transport failing or closing |
| **Handshake** | the handshake drivers, for any `Handshake` / `AsyncHandshake` | each step: hello sent or received, protocols offered and numbered, accepted or refused with the reason, deadline passed |
| **Connection** | the blocking and the async driver | call started (connection id, request id, protocol number, call), reply received or sent with its outcome, call abandoned or timed out |
| **Lockstep** | `Server` and `Client` | the same call observations |
| **Format** | the drivers, around encoding a call | started, then the call sent with its size, or the failure's code |
| **Silent failures** | where the runtime quietly recovers today | a reply over the frame limit sent as a fault, an unknown call answered with a fault, a call whose params were refused, an answer that didn't encode, a frame that didn't decode, a reply nobody waits for any more |

The drivers need nothing new from the transport to observe frames: they're
already whole at the `Transport` boundary. That keeps the finest level at frame
boundaries ([below](#three-tiers)).

**As built,** this differs from what was accepted in three ways:

- **The drivers observe frames, not a wrapper around the transport.** Every
  observation carries the connection's id, which a driver has and a transport
  doesn't. The wrapper, `Observed<T, O>`, comes with the security layers, when
  there is a place in the stack to report ([Correlation](#correlation)).
- **The drivers observe calls, not `connection::State`.** `State` does no I/O
  and doesn't know the connection's id: it hands out request ids, keeps the calls
  that wait, and turns bytes into events. The ABI is built on `State`, so where
  its observations come from is [open](#open).
- **Encoding a call is timed, decoding isn't.** Generated code decodes params
  and results, where the drivers can't see it. On the providing side, decoding
  the params, the handler and encoding the answer show as one step. Timing a
  decode is [open](#open).

### Correlation

Every observation carries what's needed to line the layers up afterwards:

- the **connection id** the runtime already assigns;
- the **request id** and **protocol number** for anything about a call;
- **where in the stack** it was seen, once there are
  [security layers](secure-channels.md#the-layer-stack)
  ([runtime#150](https://github.com/ComlineProject/runtime/issues/150)). The
  drivers are on top of the stack, so they see plaintext. An `Observed<T, O>`
  around a transport can sit below TLS and see ciphertext. The observation says
  which, from the layer stack, instead of the observer having to know where it
  was put.

### Failures: codes and facts, not text

A failure is observed as the codes and numbers the runtime already has, never
as a message. Words are added by whoever reads the observation, from text that
is fixed per code and the IR of the package the trace names:

| The observation carries | A tool shows |
|---|---|
| the error's code, e.g. `Decode { cause: Missing }` | a fixed sentence per code: "missing field" |
| the protocol and function numbers | the names, from the IR: "in `Player`, request of `join`" |
| the frame bytes, only with `PAYLOAD` | where it failed and the field itself, by decoding the frame against the IR again |
| the OS error number, for a transport failure | the OS's message for it, looked up when it's shown |

- **Nothing is formatted on the hot path.** An observation is a few integers
  copied into a record, which is what keeps observers cheap enough to leave on,
  and a trace small: the text is held once, by the tools, not repeated in every
  record.
- **The error value stays small too.** `RuntimeError` keeps codes in 4 bytes
  ([runtime#169](https://github.com/ComlineProject/runtime/issues/169)): what a
  program acts on. The detail a person needs to debug is an observation.
- **No offset, no format's message.** Where a decode failed is worth nothing
  without the frame's bytes, and with them a tool finds it by decoding the
  frame again. The same goes for a serde-backed format's (`json@1`,
  `msgpack@1`) message: the tool's own decode produces it. So the format trait
  stays as it is, and every format is observed the same way: its code.
- **A refused call's error stays with the provider, in its `Reply`.** Generated
  code decodes a call's params, so only it knows why they were refused. It
  records the error with `Reply::failed(error)`, or `Reply::dropped(error)` for
  a one-way call, and the driver hands it to the observer. The caller hears a
  fault, or nothing if the call was one-way, as it does without an observer. The
  dispatcher doesn't return the error instead, because the driver answers a
  returned error with a fault, even for a one-way call. A lockstep client would
  read that fault as the reply to its next call.
- **The OS error number comes from the transport.** A driver only sees
  `RuntimeError::Transport { cause, op }`; the `io::Error` stays in the
  transport. `Transport` gains `fn os_error(&self) -> Option<i32>`, `None` by
  default, which the driver reads right after a failure, for the observer. It's a
  channel for observers, not a way for an application to ask why a connection
  closed (which
  [runtime#168](https://github.com/ComlineProject/runtime/issues/168) turned
  down).

## Three tiers

| Tier | What | For | How |
|---|---|---|---|
| **Counters** | bytes in and out, calls, errors, faults, refusals | production, always on | an observer that counts and ignores the rest |
| **Events** | frame boundaries, handshake steps, call start and end, encode timings | debugging, traces, the playground | an observer with `EVENTS` |
| **Payload** | frame bytes, which hold the params | debugging, the playground | an observer with `PAYLOAD` too |

- **Latency isn't a counter.** A histogram needs two clock reads for each call at
  each end, which cost far more than counting does
  ([below](#between-processes-on-one-machine)). It's an observer of its own,
  beside the counting one, and only who wants it pays for it.
- **Counters aren't a runtime feature.** They're an observer that keeps counts.
  The runtime only decides, at compile time, whether to call observers at all
  and whether to hand them payloads.
- **Frame boundaries are the finest level.** There's no observation per read
  from a socket. That would be noise, and a cost on the hottest path, for almost
  nothing a frame-level observation doesn't already show.
- **What each tier really costs is measured, not guessed.** A
  [prototype](#rollout) runs each tier against the bench gate before the shape is
  fixed.

### On by default where it's cheap

*The default was changed on 2026-12-28, before it was built
([runtime#180](https://github.com/ComlineProject/runtime/issues/180)).*

- **Debug builds observe by default.** With `std` and `debug_assertions`, a
  connection that names no observer has one that prints
  [some failures](#what-the-default-prints), and records when
  [the environment asks for it](#switching-it-on). Naming an observer, `()`
  included, replaces it in every build.
- **It's one type in every build, and empty in release.** With a type for each,
  code that names it could compile in one and not in the other. Switching its
  events off isn't enough, since each connection would still hold what it's made of:
  a `Client` tried this way took 200 bytes instead of 136. With nothing in it, the
  compiler made the very same code as for `()`. So the bench gate, which runs
  release, measures what it measures today.
- **A connection can name it too,** as `FromEnv`, and then has it
  [in release as well](#switching-it-on).
- **It keeps no counters.** Code that read them would find none in release.
- **Production keeps a flight recorder.** The `Recorder` can keep only the last
  N records, in a ring of fixed size it never grows. Leaving it on costs the
  copy into the ring and the clock reads. When a call fails, or when asked, it
  hands what it holds, as `comline.trace@1` bytes, to a sink, so a failure in
  production can be looked at after the run without a log being written all
  along.
- **It records calls by default,** and everything else when asked. A call's start
  and end at each end is what a failure needs first, and it's under half of the
  clock reads.
- **The host gives the ring its memory.** A ring in the process's own memory is
  lost when the process is killed or aborts, just when it's wanted most. In a
  shared memory region or a mapped file, it's still there afterwards. The core
  only writes to the bytes it's given, so it needs neither.
- **An observer can be there and switched off.** `Option<O>` is an observer when
  `O` is, and `None` observes nothing. The choice between observers stays at
  compile time, and turning one on doesn't need a new build.
- **The sink is the host's.** The `Recorder` is in the `no_std` core and
  writes no files. With `std`, a sink can be a file; across the ABI it's the
  [buffer the host drains](#across-the-abi-a-buffer-the-host-drains).

### What the default prints

*Added 2026-12-28.* **One short line for each failure that the
program isn't told of,** rendered from its code. Those are what a driver
[recovers from](#where-observations-come-from) without telling anyone: a call whose
params were refused, a handler that panicked, a call nobody provides, a reply too
large to send. The caller hears a fault at most, and the provider's program nothing.

- **Any other failure is the program's to report.** A call that fails, a refused
  handshake and a broken connection are returned to it as errors. Printing them as
  well would say everything twice, and more than that when a connection breaks during
  a call, which is observed as two failures. Tests that expect an error stay quiet.
- **Nothing is printed while the process records.** The trace has the failure and its
  reason, and `comline trace run` would show it next to the printed line.
- **Only in debug builds,** also when a connection names `FromEnv`: in release it only
  records.
- **Printing never fails the program.** If stderr can't be written to, the line is lost.

### Between processes on one machine

*Added 2026-12-27.* A call between two processes can take under a microsecond
([IPC](ipc.md)), so a cost nobody would see over a network can be a large part of
it. This is one small call (a 23-byte struct, echoed, `comline.call@2` and
`comline.packed@1`), with both ends observed:

| Observer | Comline's own work, no OS | Shared memory, busy-waiting |
|---|---|---|
| none | 134 ns | 275 to 305 ns |
| a recorder, switched off while running | 136 ns | 308 ns |
| `Counter` | 136 ns | 306 ns |
| a recorder of everything, without a clock | 175 ns | 344 ns |
| a recorder of everything, each record timestamped | 310 ns | 424 ns |
| a recorder of calls only, each record timestamped | 227 ns | 392 ns |
| a recorder of everything, timestamped with the CPU's own counter | 194 ns | 351 ns |

Measured once, on a desktop in use (i7-6700K, in a virtual machine), over test
transports between two threads: the fastest 1% of batches, so what's compared
isn't the other programs running. Read them as proportions, not as a benchmark.

- **The clock costs about three times what recording does.** A call has nine
  observations, five at the caller and four at the provider, and reading
  `CLOCK_MONOTONIC` takes about 26 ns. The runtime's own benchmarks leave the
  clock out, since the observer brings it.
- **The CPU's own counter is much cheaper** (`rdtsc` on x86). It isn't in
  nanoseconds, so the header has to say how to convert it, and whoever reads the
  trace does the conversion.
- **So a recorder saves by recording less,** not by the runtime observing less. An
  observer that ignores an observation, and doesn't read the clock for it, pays
  next to nothing for it, so the trait needs no switch per kind.
- **Counting and being switched off are free enough to leave on,** even here.
- **Over a Unix socket none of it shows.** A call takes about 12 µs there, most of
  it waking the other process.
- **Payloads cost a copy of every frame at each end.** A call with 64 KiB of
  params goes from 3.7 to 7.2 µs.

## Payloads and secure channels

An observer is code the application chose to run in its own process. It could
already see everything the application sees, so the risk isn't a hostile
observer. **The risk is a leak by accident:** an exporter that ships payloads to
a collector in production because nobody switched it off.

- **Metadata and payload are split.** Metadata is sizes, timings, ids, outcomes
  and handshake steps. Payload is frame bytes, which hold the params. An observer
  gets payload only if it sets `PAYLOAD`, so a metadata-only observer is never
  handed the bytes at all.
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
is that form, specified in docs, like Comline's other `comline.*` entries. The
bytes are in [its own page](comline.trace@1.md); in short:

- **A header** with the trace format's version, the runtime and its version,
  the process's id, which clock the timestamps are from, and each connection's
  handshake facts: the IR hash, format and envelope, and the protocols and
  their numbers.
- **One record per observation,** with its timestamp, the fields above, and the
  payload when it was captured.
- **Every record states its length,** so a reader skips one it doesn't know. What
  [IPC](ipc.md) adds can then be recorded without a new version: how many handles
  a frame carried, and who the OS says the peer is.
- **Two ends' traces can be laid side by side.** On one machine both read the same
  clock, so together they split a call into the way there, the provider's work
  and the way back, which neither end can alone. For that a tool has to know
  which connection of one is which of the other. Connection ids are each
  process's own, so a trace also names both ends by what the transport knows
  ([how](comline.trace@1.md#two-ends-of-one-connection)).
- **No schema inside.** The package's id and version name the schema, and the IR
  hash checks it's the right one. A tool decodes payloads with the IR it fetches
  for them, so a trace stays small, and a trace taken before an
  [IR migration](ir-migrations/index.md) can still be read against the IR it was
  taken with. The hash alone can't find it: generated code passes a digest of all
  the package's schemas together, under which nothing is stored.

- **Binary.** The core writes the records, and hosts pass them on untouched
  ([below](#across-the-abi-a-buffer-the-host-drains)), so the format is the
  compact form the core can write without allocating. A readable form is a view
  the CLI prints, not a second format.

A `Recorder` observer in the core writes it.

### Exporters

Runtimes only write traces, or hand observations to a live exporter. Turning a
trace into something else is the CLI's job, so no language needs a file
exporter:

| Exporter | Shows | Where |
|---|---|---|
| **Chrome trace / Perfetto JSON** | a timeline: a track per connection, a slice per call, nested slices per layer | the CLI, from a trace; the Perfetto UI opens it in a browser |
| **pcapng** | frames, with observations as packet comments | the CLI, from a trace |
| **OpenTelemetry** | a span per call, child spans per layer, counters as metrics | live, in each language's runtime, on its own SDK; metadata only by default |
| **Prometheus** | totals, rates, latency histograms by protocol, call and outcome | live, from another process: `comline trace serve` ([below](#what-reads-it)) |
| **`tracing`** | observations as `tracing` events and spans | live, in Rust: an adapter, so `tracing` users get it without the runtime depending on it |

## Following a running process

*Added 2026-12-27.* A trace is read afterwards. Seeing calls, rates and latencies
while a process runs needs something that reads as it goes, and the process
followed should pay as little as possible for it. **So it only writes to memory,
and another process does the rest:** reading, naming, adding up, drawing and
exporting.

*As built,* on Linux: `LiveTrace` in `runtime` is the process's side, and the
`comline-trace` crate, in the runtime's repository, is the reader's.

The [flight recorder](#on-by-default-where-its-cheap) already writes to memory the
host gives it. When that memory is shared, it can be followed live, and it's still
there after a crash. The process followed makes no system call per record, opens
no socket and formats no text.

### What's in the region

| Part | Holds | Overwritten |
|---|---|---|
| **Header** | the trace header: versions, process, clock | never |
| **Connections** | each open connection's handshake facts, IR hash included | once the connection is closed and its records have left the ring |
| **Counters** | the totals [`Counter`](#three-tiers) keeps | only by newer totals |
| **Ring** | `comline.trace@1` records | the oldest first |

- **Facts and totals stay out of the ring.** In it, the record saying what a
  connection speaks would be overwritten while the connection is still open, and
  nothing after it could be named.
- **The totals stay exact** when a reader falls behind. Anything worked out from
  records, such as latencies or the count for one call, misses the records that
  reader lost, and the reader says how many bytes that was.

### Reading while it's written

The ring has one writer at a time and any number of readers, which take no lock
and never make the writer wait. Two positions make that work. Both only grow, and
both always sit between two whole records:

- **`oldest`**, where the oldest record still kept starts. The writer moves it
  past the records it's about to overwrite, before it overwrites them.
- **`written`**, where the last finished record ends. The writer moves it once the
  record is whole.

A reader copies what's between its own position and `written`, then looks at
`oldest` again. If that has passed the reader's position, what it passed may have
been overwritten during the copy: the reader drops it and goes on from `oldest`.

- **A record half written is never read,** also after the process died writing it.
- **What's read is copied out first and checked after,** as with any memory
  another process can change.
- **The core writes through atomics,** which the host lays over its memory. That
  keeps `unsafe` and the operating system's calls out of the core. On common
  CPUs these are ordinary stores. What moving `oldest` costs isn't measured yet:
  the table [above](#between-processes-on-one-machine) is for a ring nobody else
  reads.

### Many connections in one process

*Decided 2026-12-27.* A ring has one writer at a time. **A process has about one
ring for each CPU core, each behind a lock,** and a new connection gets the ring
that the fewest have. Each ring has its own totals and connection details beside
it, a [section](comline.trace@1.md#the-region) of the region. A few connections
that are very fast can each have a section of their own instead, without a lock.

One small call, both ends recorded, calls only, without a clock:

| | alone, fastest | 2 busy threads, median | 4 busy threads, median |
|---|---|---|---|
| no recorder | 133 ns | 135 ns | 146 ns |
| a section for each connection | 196 ns | 200 ns | 258 ns |
| a section and its lock for each thread | 225 ns | 228 ns | 242 ns |
| 4 sections, connections spread over them | 223 ns | 228 ns | 775 ns |
| one section for all | 226 ns | 1,591 ns | 3,184 ns |

Measured as [above](#between-processes-on-one-machine). The threads do nothing but
call, so this is the worst case. With 4 threads the 8 ends share 4 sections, so two
threads meet at each.

- **One section for all** is fine while calls are slow or few, and collapses when
  they're neither.
- **A section for each connection** is the fastest, but its memory grows with the
  number of connections: 1,000 of them with 1 MiB each take 1 GiB.
- **The lock is taken only for what's kept.** Frames that are only counted are added
  to the totals with the connection's next record, or when it ends, so the totals can
  be a frame or two behind until then.
- **The clock can't be assumed cheap.** In a virtual machine, reading
  `CLOCK_MONOTONIC` can become a system call: on the machine measured it went from
  26 to 870 ns within a day. The host picks the clock, and has to check.

### Switching it on

*Added 2026-12-28.* A process can only be followed if something in it
writes the records, so that has to be compiled in. **An environment variable then
switches it on for one run,** without a new build:

| `COMLINE_TRACE` | |
|---|---|
| not set, empty or `0` | nothing is recorded |
| `1` | recorded in [the usual place](#where-the-region-is) |
| an absolute path | recorded in that directory |

Anything else is an error, so a typo doesn't look like a program without calls.

- **In a debug build it takes no code.** The
  [default observer](#on-by-default-where-its-cheap) reads the variable.
- **In a release build, a connection names that same observer:**
  `builder.observer(FromEnv::new())`. Switched off, a call took 136 ns where one
  without a recorder took 134.
- **It's the same one because naming an observer replaces the default,** in debug
  builds too. If release builds needed another, a program that has it would lose the
  [printed failures](#what-the-default-prints) while developing, and its other
  connections would record to a second trace.
- **All of them share [one trace](#one-trace-for-the-process).**
- **It never switches payloads on.** What calls carry is recorded only if the code
  says so.
- **It's read once, when the trace is opened.** Switching on a process that already
  runs would need readers to write to it, and they only read.
- **Child processes inherit it,** as any variable. Each records to a region of its
  own.
- **A program with more rights than whoever started it ignores it,** such as a setuid
  one: it would write where the caller says.

*As built,* generated code has the default since `comline/rust` 0.3.0
([how to use it](../reference/tools/cli/index.md#following-a-program)). `LiveTrace` stays,
for a program that wants payloads or other settings of its own, and
`LiveTrace::builder()` can still ask the environment.

`comline trace run -- <command>` is the short way while developing. It starts the
command with the variable set and shows what `watch` shows, from the first call and
without looking up a process id.

- **It follows what the command starts, too.** The variable names a directory of this
  run's own, so what records there was started by it: with `cargo run`, that's the
  program, not Cargo.
- **The program's own output scrolls above the table.** It goes through a pipe, so the
  program doesn't see a terminal.
- **It ends with the program,** and with its exit code.

**As built,** where this said nothing:

- **What `comline` says goes to stderr,** so stdout is the program's alone and can be
  piped on. With `--plain`, or when stderr isn't a terminal, there's no pipe: the
  program keeps `comline`'s own output, and each call is a line.
- **One process is shown at a time:** the first that records, then the next. Others that
  record meanwhile are named.
- **The run's directory is removed at the end.** The trace of a process that was killed
  stays only if the command failed and nobody stopped it, for the newest three such
  runs. Most servers die of Ctrl-C, so otherwise nearly every run would leave one in
  memory.

### One trace for the process

*Added 2026-12-28.* What `FromEnv` and the default record goes to one
trace, which the runtime keeps for as long as the process runs.

- **It's opened at the first thing one of them observes,** which takes about a
  millisecond. Not when a connection is built: a builder starts with the default, so a
  program that names other observers would leave a trace that nobody writes to.
- **It's removed at exit,** through a hook that the runtime gives the system. Only the
  process that opened it does: a forked child that exits would remove its parent's.
- **A panic in `main` ends the process normally,** as far as the hook can tell, so its
  trace goes too. `comline trace run` has shown it by then.
- **An observer can't return an error.** So a wrong value, or a trace that can't be
  opened, is said once on stderr, and the program goes on. So is a variable that asks
  for a trace where none can be made, such as [outside Linux](#open): ignoring it would
  look like a program without calls.
- **A process can still have several.** A program can open a `LiveTrace` with settings
  of its own, and one that links two versions of the runtime has a trace from each. So
  tools follow the process, not the file
  ([cli#259](https://github.com/ComlineProject/cli/issues/259)).

### Several programs at once

Each process has a region of its own, which nobody else writes to, and readers only
read. So programs that record at the same time don't disturb each other. Tools have
to tell them apart, though, and a process id says little.

*Added 2026-12-28.* **A trace holds its program's name,** in its
[header](comline.trace@1.md#header):

- **By default it's the executable's file name.** Code can set another, and
  `COMLINE_TRACE_NAME` comes before both. It's needed where that file name says
  nothing: `server`, or `node` and `python`, which run every program written for them.
- **`serve` labels by it,** so programs that share an executable's name can be told
  apart.
- **The newest traces of killed processes are kept for each program,** three of them
  and 16 in all, so a program that keeps crashing doesn't push out the trace another
  one left.

### What reads it

| | Command | Shows |
|---|---|---|
| **While developing** | `comline trace watch` | calls as they happen, with the schema's names; rates, latencies and failures. In the terminal first, then a page in the browser |
| **In production** | `comline trace serve` | the same numbers at `/metrics`, for Prometheus to collect and Grafana to draw |

- **Developing needs one command.** Prometheus and Grafana are two services to run
  and set up, they collect every few seconds, and they keep totals. The question
  while developing is usually about one call.
- **Production uses what's already there.** Prometheus keeps the history, and
  Grafana draws it and raises alerts. Comline would ship a Grafana dashboard for
  its metrics, not write another one.
- **Histograms are made by the reader.** The process pays for the timestamps, as
  any latency costs, and not for adding them up.
- **Metric labels are program, side, protocol, call and outcome.** The side tells
  calls made from calls answered. Never a process, a connection or a request id: each
  new value is a new series in Prometheus, and those never stop coming.
- **One `serve` is enough for all of a user's processes.** Those of one program are
  added up, and one that ended still counts, so a total never goes back.
- **The browser page should share the playground's views** ([below](#seeing-it))
  instead of drawing the same things a second time.
- **OpenTelemetry in the process stays an option,** for whoever can't run a second
  process or wants Comline's spans inside their own.

### Who may read it

- **Only the user running the process,** through the region's file permissions.
- **It holds payloads only if the recorder keeps them,** which it doesn't by
  default. `/metrics` never shows them.
- **`/metrics` listens on this machine only,** unless told otherwise.

### Where the region is

On Linux, a file per process in `comline/trace`, in the user's runtime directory
(`$XDG_RUNTIME_DIR`). It's kept in memory, only that user can open it, and a
reader finds the processes it can follow by listing it. Other systems need a
place of their own ([open](#open)).

- **The process holds a lock on its file until it ends,** however it ends. That's how
  others know it runs, also when its id was given to another process.
- **It removes the file when it ends normally.** A killed process leaves its file
  behind, so its last calls can still be read. The next process to record removes the
  oldest of those and keeps [the newest few of each program](#several-programs-at-once).
- **A system service has no user's runtime directory.** It's given a directory
  instead, [with the variable](#switching-it-on) or in code. It has to be in memory,
  such as one under `/run`: anywhere else, the system writes the records to disk every
  few seconds. `watch` and `serve` look there with `--directory`, run as the service's
  user.

### Where it doesn't reach

Another machine, a browser, and a target without shared memory. There the host
drains the records and sends them itself, as it does
[across the ABI](#across-the-abi-a-buffer-the-host-drains). They're the same
records, so the same viewer can read them.

## Seeing it

- **The playground and the simulator** use the runtime's own observations
  instead of guessing. `classify` goes, and the inspector gains:
  - a **layer tree** per frame: transport frame, then envelope, then the
    decoded call with the schema's names;
  - a **sequence diagram** of the calls between nodes;
  - a **waterfall** per call: encode, send, wait, decode, dispatch.
- **The CLI** reads traces: `comline trace view` decodes one with the schema
  of the package it names, and `comline trace export` converts it to Perfetto or
  pcapng. `comline trace watch` and `comline trace serve`
  [follow a running process](#following-a-running-process), and
  `comline trace run` starts one.
- **The observatory** stays a site of results over time. Benchmarks can report
  where time went per layer (format, envelope, transport) instead of one total,
  from the same observations.
- **Wireshark is deferred.** It earns its place where nobody can add an observer
  to the process: a third-party peer, a production box. Until a trace format
  exists, `comline trace view` over a pcapng may cover the same need. If it
  doesn't, the shape is one generic dissector that reads the IR and picks the
  schema by IR hash, not a dissector generated per schema.

## Other languages and the FFI

Other languages run on the [shared core](shared-runtime-core/index.md) through
its C ABI (TypeScript through wasm). The ABI is sans-IO: every incoming frame
goes through `comline_connection_feed`, every outgoing one comes out of
`encode_request` / `encode_reply`, and the handshake, request ids and waiting
calls are the core's. **So the core produces the observations, once, for every
language, and a host only adds what happens outside it.**

| Where | What | Written |
|---|---|---|
| **The core** | handshake steps and refusals; calls started, replied, stale or abandoned; frames that don't decode; frame limits hit; frame bytes (payload tier); counters; the records, already as `comline.trace@1` | once |
| **The host** | the clock; when frames really crossed the socket; handler run time; timeouts; value encoding and decoding while codecs are per language; what the core never sees (custom envelopes, TypeScript's no-core fallback) | per language, small |
| **Tools** | converting traces (Perfetto, pcapng), naming payload values with the IR, the viewers | once, in the CLI and the simulator; never in a runtime |

### Across the ABI: a buffer the host drains

- **One source of observations.** The core's hook is the `Observer` trait. The
  FFI crate implements it as a writer into a per-connection buffer, so a Rust
  application and an ABI host get the same observations from the same code. **As
  built,** the hooks are in the Rust drivers, which the ABI doesn't go through,
  so this part is [open](#open) again.
- **Off unless asked for,** in `comline_config`, with the tier (events, or
  events and payloads). Off, nothing is written and nothing is checked beyond
  that, which the [stage 1 gates](shared-runtime-core/verification.md) measure.
- **The host drains after a call.** A flag on `comline_event`, like
  `COMLINE_EVENT_SEND`, says observations are waiting; a drain call copies them
  out.
- **The records are trace records.** To keep a trace, a host writes a timestamp
  record and then the drained bytes, untouched. It parses nothing.
- **Timestamps per batch.** An ABI call takes microseconds, so stamping a batch
  when it's drained loses nothing worth having. The timings that matter, socket
  I/O and handlers, are the host's own records. The core still never reads a
  clock.
- **For an observer in the host's language,** a call reads the next record into
  a struct view, as `comline_event` does for frames, so no host parses the
  format itself.
- **Not a callback per observation.** From wasm that's a call into JavaScript
  for every frame; draining once per ABI call costs one.

### What each language writes

- **Rust:** nothing extra. Its blocking and async drivers are the host and add
  the host records themselves.
- **TypeScript:** the binding (switch it on, drain, read records), the
  timestamps, host records in `connection.ts`'s read loop and dispatch, and an
  `Observer` type in TypeScript's idiom. Its tiers are runtime checks, so an
  absent observer costs a branch.
  - **The no-core fallback and custom envelopes** get only the host's
    observations (frames, calls as TypeScript sees them, timings). This limit
    is documented rather than closed by writing the core's logic again in
    TypeScript.
- **Later hosts** (napi, Go, C) write the same thin binding.
- **Live OpenTelemetry export** is the one part per ecosystem: users want their
  own SDK's pipeline, so each language maps records to spans. It's small, and
  optional. The core could encode OTLP itself, leaving the host only to send
  it; that stays a later option.

## Rollout

| Step | Where | Changes the wire | Done |
|---|---|---|---|
| Prototype: `Observer`, set in the builders, hooks in the blocking `Connection`, `Server` and `Client`, a counting observer and a recording one in tests; each tier's cost against the bench gate | runtime | no | [runtime#182](https://github.com/ComlineProject/runtime/pull/182) |
| Generated code: a refused call's error kept in its `Reply`, and connections, clients and services that take an observer ([comline-rust#196](https://github.com/ComlineProject/comline-rust/issues/196)) | comline-rust | no | [comline-rust#197](https://github.com/ComlineProject/comline-rust/pull/197) |
| The same in the async driver and the handshake drivers | runtime | no | [runtime#236](https://github.com/ComlineProject/runtime/pull/236) |
| `comline.trace@1` specified ([its page](comline.trace@1.md)) | docs | no | [docs#288](https://github.com/ComlineProject/docs/pull/288) |
| The package's id and version, observed when a handshake starts | runtime | no | [runtime#241](https://github.com/ComlineProject/runtime/pull/241) |
| What the format needs and nothing observes yet: both ends' addresses or process ids ([runtime#240](https://github.com/ComlineProject/runtime/issues/240)) | runtime | no | |
| `Option<O>` as an observer | runtime | no | [runtime#244](https://github.com/ComlineProject/runtime/pull/244) |
| An observer that keeps call latencies | runtime | no | |
| The `Recorder`, in the core, with its flight-recorder ring in memory the host gives it, laid out so another process can follow it | runtime | no | [runtime#243](https://github.com/ComlineProject/runtime/pull/243), [runtime#244](https://github.com/ComlineProject/runtime/pull/244) |
| The host's side of a shared region, in `runtime-std-extra`: creating it, its permissions, mapping it | runtime | no | [runtime#245](https://github.com/ComlineProject/runtime/pull/245) |
| Two observers on one connection, `(A, B)` | runtime | no | [runtime#254](https://github.com/ComlineProject/runtime/pull/254) |
| `FromEnv`, the same observer by default in debug builds, and the fixed text per error code; `LiveTrace` moved into `runtime`, its system calls into a crate below ([runtime#180](https://github.com/ComlineProject/runtime/issues/180)) | runtime | no | [runtime#253](https://github.com/ComlineProject/runtime/pull/253), [runtime#254](https://github.com/ComlineProject/runtime/pull/254) |
| That default in the connections and clients of generated code | comline-rust | no | [comline-rust#228](https://github.com/ComlineProject/comline-rust/pull/228) |
| All the traces of a process in `watch` and `run` ([cli#259](https://github.com/ComlineProject/cli/issues/259)) | cli | no | [cli#261](https://github.com/ComlineProject/cli/pull/261) |
| `Observed<T, O>` around a transport, with the layer stack ([runtime#150](https://github.com/ComlineProject/runtime/issues/150)) | runtime | no | |
| The ABI: the buffer observer, the config switch, the drain call and its flag, the record view; costs against the stage 1 gates | runtime (ffi) | no | |
| The simulator on the runtime's observations; `classify` removed | simulator | no | |
| Layer tree, sequence diagram and waterfall | playground | no | |
| `comline trace view` / `export` (Perfetto, pcapng) | cli | no | |
| `comline trace watch`, in the terminal | cli | no | [runtime#247](https://github.com/ComlineProject/runtime/pull/247), [cli#252](https://github.com/ComlineProject/cli/pull/252) |
| `comline trace serve` for Prometheus, and a Grafana dashboard | cli | no | [cli#253](https://github.com/ComlineProject/cli/pull/253) |
| The program's name in a trace's header, and the traces of killed processes kept for each program | docs, specification, runtime, cli | no | [specification#48](https://github.com/ComlineProject/specification/pull/48), [runtime#250](https://github.com/ComlineProject/runtime/pull/250), [cli#256](https://github.com/ComlineProject/cli/pull/256) |
| `COMLINE_TRACE`, and `--directory` for `watch` and `serve` | runtime, cli | no | [runtime#251](https://github.com/ComlineProject/runtime/pull/251), [cli#256](https://github.com/ComlineProject/cli/pull/256) |
| `comline trace run` | cli | no | [cli#257](https://github.com/ComlineProject/cli/pull/257) |
| `comline trace watch` in the browser, with the playground's views | cli, playground | no | |
| OpenTelemetry and `tracing` exporters | runtime | no | |
| The TypeScript binding and host records | comline-typescript | no | |
| Per-layer benchmark breakdowns | runtime, observatory | no | |
| Guide: observing a connection | docs | no | |

Nothing here changes the wire.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Observing as interceptors | an interceptor can change the outcome and is a layer in the stack; a read-only, compiled-away hook is safer and cheaper |
| `tracing` as the primitive | not available everywhere the runtime is (`no_std`, the FFI, the simulator's clock); an adapter gives `tracing` users the same |
| The runtime reads the clock | needs `std` for `Instant`, and the simulator would have to override it; the observer timestamping costs nothing |
| Counters as a runtime tier | they're just an observer; the runtime only needs to know whether to call observers and whether to hand them payloads |
| A switch in the trait per kind of observation | an observer that ignores one already pays next to nothing for it; what costs is the clock, which it reads itself |
| A coarse clock for the recorder | cheap, but it moves every few milliseconds, longer than most calls |
| An observation per socket read | noise and hot-path cost for little a frame boundary doesn't show |
| `require_confidential` refusing payload observers | it's a promise about the wire; an in-process observer isn't on it |
| Emitting OpenTelemetry from the runtime | ties every user to one ecosystem; an exporter is optional |
| A Prometheus endpoint in the process | a socket, a thread and histograms in every process and every language; one reader does it for all of them |
| Prometheus and Grafana for local development too | two services to set up, numbers every few seconds, and no single call to look at |
| A default observer type for debug and another for release | code that names it can compile in one and not in the other; one that's empty in release costs as little |
| A default in `runtime-std-extra`, named by generated code | a second crate for all generated code, and nothing for connections written by hand |
| Another observer for following a release build | naming it replaces the default in debug builds, which then lose what it does |
| The default printing every failure | most are returned to the program as well, and one can be observed twice |
| Switching following on in debug builds only | it's wanted most where a problem shows, which is often a release build; switched off, it costs next to nothing |
| Switching it on in a running process, by a signal or from the reader | signals belong to the program, and readers would need to write to the region; it can be added if it's missed |
| Injecting the recorder into a program built without it | what a call is, is only known in the code generated for it |
| Following only the process `trace run` starts | with `cargo run` or a script, that's not the one that records |
| Sending each record to a viewer over a socket | a system call costs more than the recording; it's for [where shared memory doesn't reach](#where-it-doesnt-reach), in batches |
| Tracy, or another profiler, as the live viewer | a fine timeline, but it knows neither schemas nor protocols, and calls that overlap on one thread fit it badly |
| A Wireshark dissector generated per schema | another generator to keep up for what one IR-driven dissector does |
| The schema inside every trace | the package's id and version name it; tools fetch the IR, as everywhere else |
| Observations produced per language | the core already sees every frame, the handshake and the call state; doing it again per language is the rewrite the shared core exists to avoid |
| A callback per observation across the ABI | from wasm, a call into JavaScript for every frame; draining once per ABI call costs one |
| File exporters in every runtime | runtimes write `comline.trace@1`; the CLI converts it, once |
| Formatted messages in observations | a cost on every failure and text repeated in every record; codes and numbers are rendered once, by the tools |
| Byte offsets and format messages in observations | the format trait would have to report them; with the frame bytes a tool decodes again and finds both |
| Growing `RuntimeError` to carry the detail | the message, the part a person needs, still needs allocation; observations carry the detail at no cost to every call's `Result` ([runtime#169](https://github.com/ComlineProject/runtime/issues/169)) |
| A JSON Lines trace format | the core writes records without allocating and hosts copy them untouched; a readable form is a CLI view |

## Decided in review

- **Sampling is deferred.** The
  [flight recorder](#on-by-default-where-its-cheap) already keeps only what
  matters for a failure, without sampling. Sampling comes after real use shows
  what's needed.
- **The flight recorder's ring is measured in bytes,** since records with
  payloads vary in length. By default it's written out on a failed call or a
  refusal, and whenever asked.
- **Two ends are paired by what the transport knows** (decided 2026-12-27): a
  socket's two addresses over TCP, the process ids the OS reports over a Unix
  socket. Nothing changes on the wire. It can't tell two Unix sockets between the
  same processes apart, so the trace format keeps room for an id a later
  handshake could give both ends.
- **Where the observers ship:**
  - the `Observer` trait, a counting observer and the `Recorder` in `runtime`'s
    core, `no_std`;
  - the debug default and its printer in `runtime`, behind `std`;
  - `LiveTrace` in `runtime` too (changed 2026-12-28): the default opens it, and
    `runtime-std-extra`, where it's built, depends on `runtime`. It's behind a feature
    that's on by default;
  - what `LiveTrace` asks of the system, in a small crate below `runtime`: shared
    memory, file locks and the clock. That keeps `unsafe` and system calls out of the
    core, as [the recorder does](#reading-while-its-written);
  - the OpenTelemetry and `tracing` adapters in `runtime-std-extra`, since they
    bring in other crates.
- **What the move costs is build time.** `rustix`, which makes the system calls, took
  about 5 s of a clean debug build, on Linux only. Cargo can't leave a dependency out of
  release builds. Whoever uses a generated crate can't switch the feature off either:
  its manifest takes the runtime's default features, and Cargo adds features together.
  `no_std` builds and the C ABI don't have it.
- **One decoder names payload values:** a Rust decoder driven by the IR, which
  the CLI and the simulator both use. Two decoders would drift apart.

## Open

- **Where the region is outside Linux.** It needs memory other processes can open,
  a way to list it, a way to tell whether its process still runs, and someone to
  remove what a killed one leaves behind. Until then, following works on Linux only.
- **Where the ABI's observations come from.** The drivers raise them, and the ABI
  is built on `connection::State`, below the drivers. Either the ABI's own
  functions raise them as well, or what both need moves into `State`
  ([runtime#162](https://github.com/ComlineProject/runtime/issues/162)).
- **Timing a decode.** The drivers can't see where one ends, so a
  [waterfall](#seeing-it) can't show decoding apart from the handler. Either
  generated code reports it, or the driver hands generated code a format that
  does.
