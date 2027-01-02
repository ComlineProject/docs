# IPC

Status: **draft** · Handles are typed, one type per kind (decided
2026-11-02), with `read` and `write` rights (decided 2026-12-26), and refused over
a transport that can't carry them (decided 2027-01-01) · First use:
[user-space drivers](#first-use-user-space-drivers) · Builds on [Transports](transports.md) and
[Connections](connections.md) · Handles answer part of the open
[capabilities design](https://github.com/ComlineProject/docs/issues/98) · The
first step of [Comline for systems software](systems-software.md) ·
[Envelopes](#envelopes) laid out against
[Dependency protocols, Part 1](dependency-protocols/capabilities.md)

**The question:** what does Comline need to be a good interface between
processes on one machine, beyond what a network connection needs?

Where things stand:

- **The runtime calls itself an RPC/IPC runtime,** but nothing designs IPC.
  The [runtime contract](../design/core-target-contract.md) lists Unix sockets
  and in-process among transports and stops there.
- **What already suits IPC:** the Rust runtime's lowest tier is `no_std` with
  no allocator; dispatch is synchronous; decoders refuse hostile lengths before
  allocating; generated code forbids `unsafe`; the shared runtime core has a C
  ABI.
- **[Connections](connections.md)** plan peer information from the transport
  in each connection's state, and interceptors that can reject calls (for
  authorization) before they reach a handler.
- **[Transports](transports.md)** is a draft: optional declarations, transport
  profiles with stated facts, and a "transport fit" guarantee where declared.

## What makes IPC different

| Topic | Over a network | Between processes |
|---|---|---|
| Transports | TCP, UDP, WebSocket | Unix sockets, pipes, shared memory, and each platform's own IPC |
| What can be sent | bytes | bytes, **and handles**: file descriptors, shared memory, endpoints to call |
| Large payloads | copied | can be shared in place, through shared memory |
| Who the peer is | what the peer proves (TLS) | **what the OS reports:** its process, user, sandbox |
| A peer that dies | noticed by a timeout | **reported by the OS** at once |
| Versions | independent deployments | often shipped together, but partial updates still mix versions |
| Latency | milliseconds | microseconds: per-call overhead dominates |

### What a call costs

One round trip of a small call (a 23-byte struct, echoed) between two Linux
processes, with the Rust runtime, `comline.call@2` and `comline.packed@1`.
Measured once on 2026-12-26, on a desktop in use (i7-6700K), with test
transports except for TCP. Read them as orders of magnitude, not as a benchmark:

| | Median |
|---|---|
| Comline's own work, both ends, no OS | 0.4 µs |
| A Unix socket, without Comline | 13 to 14 µs |
| Comline over a Unix socket | 16 to 18 µs |
| Comline over TCP loopback | 32 to 34 µs |
| Comline over shared memory, sleeping until woken | 11 µs |
| Comline over shared memory, busy-waiting | 0.4 µs |

Waking the other process is most of the cost. So a shared-memory ring gains
little by itself: it pays off when a side busy-waits, or when one wake-up
covers many calls.

## First use: user-space drivers

Decided 2026-12-26: the first use IPC is designed and proven against is a
**user-space driver and its clients**. This is use 1 of
[Comline for systems software](systems-software.md). Comline describes the
boundary between the driver and its clients. The driver's other side, the
hardware (VFIO, libusb, registers), stays hand-written.

The rest of this section is proposed, for Linux first.

### Calls for control, shared memory for data

The driver hands its buffers over once. After that, calls only say which buffer
is meant:

```ids
protocol Camera {
    function start(width: u32, height: u32) -> bool;
    /// Every frame buffer, in one region the client can only read.
    function buffers() -> memory(read)[max 33554432];
    /// Gives a buffer back to the driver.
    function release(buffer: u32);
}

@provider = Client
protocol CameraEvents {
    function frame_ready(buffer: u32, length: u32, sequence: u64);
}
```

- **`Camera` works on one machine only.** It returns `memory`, so its connection has
  to [declare a transport](transports.md#handles-need-a-transport-that-carries-them)
  that carries it, such as `unix_stream@1`.
- **Backpressure comes from the buffers.** Their number is fixed, and the
  driver can't announce a frame until one is free, so a slow client can't make
  a queue grow. This needs no streams.
- **Events with no buffer,** such as key presses, still need a limit on the
  queue and a rule for what happens when it's full.
- **What it suits:** at tens of microseconds per round trip, cameras, input,
  sensors, serial and most USB devices. Fast storage and networking need many
  operations per wake-up.
- **The client's indices are untrusted.** The driver checks that a released
  buffer exists and is one that client holds.

### What a driver needs

| Need | What it asks |
|---|---|
| **A client dies** | the driver takes its buffers back, but reuses one only once the device has stopped using it |
| **The driver restarts** | clients reconnect, and ask for the buffers again: the old region belongs to the old driver |
| **Several clients** | one slow call mustn't hold up the others. A blocking `Connection` handles one request at a time, so this is the async driver, with a limit on its send queue, which has none today |
| **Cancellation** | a call waiting on the device can be given up, and the driver told. Not designed yet |
| **Who may open the device** | the [identity the OS reports](#who-the-peer-is), checked before any call is served |

### Order of work

1. **`unix_stream@1`.** Framing works over any byte stream since 2027-01-03
   ([runtime#270](https://github.com/ComlineProject/runtime/pull/270)), a Unix socket
   included, but without handles. The
   [operations that test a transport](transports.md#proving-a-transport) are designed
   with it.
2. **Peer identity and peer death.**
3. **`memory` and `file` handles,** with their rights. The runtime's `Transport`
   sends and receives only bytes, so its interface changes.
4. **A simulated camera driver,** so CI covers crashes and buffer reuse without
   hardware.
5. **A driver for one real USB device.**

`remote`, `receiver`, D-Bus and the shared-memory ring come after.

## IPC transports

An **IPC transport** reaches only processes on the same machine. A **network
transport**, such as TCP, can reach another machine
([the two words](transports.md#ipc-and-network-transports)).

Profiles in the [transports](transports.md#transport-profiles) shape, with three
facts IPC adds:

- **`handles`:** which kinds of handle the transport can carry, and how many
  per message (Linux allows 253 file descriptors per message; a Zircon channel,
  64);
- **`peer_identity`:** what the OS reports about the peer;
- **`peer_death`:** whether the OS reports a peer's exit.

Network transports state these facts too, so the compiler can refuse what one
can't do: `tcp@1` carries no handles, and the OS doesn't report who its peer is.

| Profile | Boundaries | Handles | Peer identity | Peer death |
|---|---|---|---|---|
| `unix_stream@1` | a stream | file descriptors | process, user, group | on close |
| `unix_seqpacket@1` | messages | file descriptors | process, user, group | on close |
| `pipe@1` (anonymous pipes, stdio) | a stream | none | the parent knows its child | on close |
| `windows_pipe@1` | messages or a stream | handles, duplicated by the sender | the client's process and token | on close |
| `memory_ring@1` (a shared-memory ring, Comline's own, later) | messages | none in the ring | from the handle that set it up | needs a side channel |
| Platform IPC, each its own profile: Mach and XPC (macOS), Binder (Android), D-Bus (Linux), ALPC (Windows), Zircon channels (Fuchsia) | messages | each platform's own | each platform's own | each platform's own |
| `postmessage@1` (browsers, workers, Electron) | messages | transferable objects (`MessagePort`, `ArrayBuffer`) | the origin | page or worker lifetime |

## Handles

A handle is something the OS lets one process give another: an open file, a
shared memory region, an endpoint of another channel. It travels **beside** the
bytes, not in them.

### The options

| | In the schema | In one line | Assessment |
|---|---|---|---|
| **H1** | `handle` | one opaque type for any handle | rejected: a receiver can't tell a file from a memory region, so it can't check what it was given |
| **H2** | `file`, `memory`, `channel`, and endpoints of a protocol | **a type per kind of handle**, each checked on arrival | **decided** 2026-11-02 |
| **H3** | nothing: handles are a transport feature, passed beside calls | handles outside the schema | rejected: the schema couldn't say which call carries which handle, so nothing could check it |

### H2: a type per kind

| Type | What it is | Rust | C |
|---|---|---|---|
| `file` | an open file, socket or pipe | `OwnedFd` / `OwnedHandle` | `int` / `HANDLE` |
| `memory` | a shared memory region; `memory[max N]` bounds its size in bytes | a mapped-region type | a descriptor and a size |
| `channel` | a raw IPC endpoint | the transport's endpoint | its handle |
| `remote Orders` | an endpoint to **call** protocol `Orders` | a client for `Orders` | a client handle |
| `receiver Orders` | an endpoint to **serve** `Orders` | a server binding for `Orders` | a server handle |

`remote` and `receiver` are capabilities in the Cap'n Proto and Mojo sense: a
call can hand the peer a new, typed connection. That's the capabilities part of
the open design.

```ids
protocol Files {
    /// Opens a file and hands it to the caller.
    function open(path: char[max 4096]) -> file;
    /// Shares a frame buffer without copying it.
    function frame() -> memory[max 8388608];
    /// Gives the caller its own session, served on a new channel.
    function session() -> remote Session;
}
```

**How they work, whichever spelling is chosen:**

- **On the wire,** a handle is encoded as its index in the message's
  attachments: a `u32` in `comline.packed@1`, a number in `json@1`. The handles
  themselves go through the transport.
- **Checked on arrival:** the decoder checks each handle is the kind the schema
  says (`fstat`, `zx_object_get_info` and their equivalents), and that the
  message carries exactly the handles its body refers to. An unexpected or
  wrong handle is refused, and closed.
- **Ownership moves:** sending a handle gives it away; the sender keeps a copy
  only by duplicating it first. A received handle is owned by the receiver.
  Every handle in a refused message is closed, so nothing leaks.
- **Bounded like everything else:** an array of handles needs a maximum, and
  the transport's own limit per message is part of transport fit.
- **Transport fit becomes required, not optional:** a protocol that sends a
  handle can only run over a transport that carries that kind. That's checked
  at build, against the transports declared ([Transports](transports.md)), and
  a connection with a protocol that uses handles must declare one. Any other
  transport is an error that
  [can't be given up](transports.md#handles-need-a-transport-that-carries-them)
  (decided 2027-01-01).
- **One handle decides for its whole protocol,** which then works only where
  that handle does. A service that should also work over a network puts the
  functions that use handles in a protocol of their own, in a
  [set](named-connections/index.md) that runs over an IPC transport.
- **Version comparison:** changing a handle's kind is breaking.
- **Languages:** Rust and C map to the OS types. TypeScript has handles only in
  Node (file descriptors over Unix sockets, in limited cases) and in browsers
  (transferables over `postMessage`); its support claim says which.

### Rights

A right restricts what the receiver can do with a handle: read but not write,
map but not execute. It matters most for handing a sandboxed process a
**read-only** view of a buffer or a file. Some systems attach rights to every
handle (Zircon: read, write, map, duplicate; Mach: send and receive rights).

**Decided 2026-12-26: R2,** `read` and `write`, designed together with handles.
Adding rights later would tighten existing protocols, a breaking change, and
read-only sharing is the real security need.

| | Option | Trade-off |
|---|---|---|
| **R1** | no rights in the schema: the kind only | simplest; the receiver can do whatever the OS lets the handle do |
| **R2** | a small portable set in the schema (`read`, `write`), as in `memory(read)` | the sender drops extra rights before sending, and the decoder verifies them. Every platform can express read and write: a file's open mode and sealed shared memory (`memfd` seals) on Linux, access masks on Windows, rights on Zircon |
| **R3** | each platform's full set of rights | the most precise, but not portable |

**A right binds the receiver, not the sender.** `memory(read)` stops the receiver
from writing. The sender may still write, as a driver filling its buffers does,
so a read-only region can still change while it's being read
([Zero copy](#zero-copy)).

What a handle allows when its type states no right is open.

## Envelopes

What runs inside a connection over an IPC transport. An envelope is described
by the facts and limits of
[Dependency protocols, Part 1](dependency-protocols/capabilities.md). IPC
asks for things no network envelope has had to state, and an envelope that
can't state them doesn't belong over IPC.

There are three kinds:

- Comline's own envelopes, run over IPC transports.
- Envelopes for **channels handed over in a call** (`remote P`, `receiver P`).
- Each **platform's own** envelope, for talking to its services.

### What IPC asks of an envelope

| Need | Why | What it asks |
| --- | --- | --- |
| **Handles belong to one frame** | the decoder checks that a message carries exactly the handles its body refers to | something must say which handles arrived with which frame: the transport or the envelope ([below](#who-ties-handles-to-a-frame)) |
| **Low per-call overhead** | calls take microseconds, so the header is a large share of the work | fixed-width headers at fixed offsets, with no varints ([`comline.call@4`](dependency-protocols/comline.call@4.md#why-fixed-widths)) |
| **One-way calls and events** | OS services push events and notifications | one-way calls marked in the frame, so a receiver never answers one |
| **Calls in both directions** | callbacks into the client | `directions = both` |
| **Handles in replies** | `-> file` | a reply carries handles like a request does. A fault carries none, and whatever the provider meant to send is closed |
| **Channels created by calls** | `remote P` and `receiver P` | an envelope and an agreement for the new channel ([below](#channels-handed-over-in-a-call)) |
| **A peer that dies** | the OS reports it | nothing from the envelope: the transport closes the connection, and every pending call fails |

### Who ties handles to a frame

| | Who | How | Trade-off |
| --- | --- | --- | --- |
| **T1** | the transport | A message transport (`unix_seqpacket@1`, Zircon and Mach channels, Windows message pipes, `postmessage@1`) delivers handles with the message. A stream transport (`unix_stream@1`) sends a frame's handles in the same `sendmsg` as the frame, and its length prefix gains a handle count, so the receiver takes exactly that many | frames are the same bytes over TCP and IPC, and the envelope states nothing new. Each stream transport needs the count |
| **T2** | the envelope | the frame's header states how many handles it carries, as D-Bus's `UNIX_FDS` field does | every envelope that runs over IPC grows a field, or gets an IPC version of its own |

**Decided 2026-11-14: T1.** It's the model above, where handles travel beside the bytes:
the transport carries the handles, the format encodes their indices, and the
envelope carries the bytes. Comline's own envelopes then state `handles =
by_transport`. A platform's envelope that counts or lists handles states that
instead (see [Facts IPC adds](#facts-ipc-adds)).

The most handles one message can carry is the transport's limit (253 file
descriptors per message on Linux, 64 handles on a Zircon channel), unless a
envelope that counts them states a lower one. The build checks each call's
largest number of handles against it, which is why an array of handles needs
a maximum.

### Comline's own envelopes over IPC

| envelope + handshake | Over IPC | Request / reply header |
| --- | --- | --- |
| [`comline.call@4`](dependency-protocols/comline.call@4.md) + `comline.handshake@3` | **the default:** fixed widths, one-way marked, several packages, compatible versions connect | 9 / 7 bytes, a one-way 5 |
| `comline.call@3` + `comline.handshake@2` | works, for one package. Varint numbers cost branches on every call | 11 to 15 / 10 to 12 bytes |
| `jsonrpc@1` | for scripted peers: Node, browsers over `postmessage@1`, Electron | JSON text |
| `comline.call@2` + `comline.handshake@1` | works, but every peer must be rebuilt from identical schemas, which partial updates break | 12 / 10 bytes, a protocol past 127 one more |

The handshake costs one message each way, once per connection, and IPC
connections usually live as long as the process.

### Channels handed over in a call

A call returning `remote Session` hands the caller a new channel endpoint,
already typed by the schema. What runs on that channel:

- **The envelope and format are the parent connection's.** They're stated once,
  by the package, not chosen per channel.
- **Every child channel starts with a handshake** (decided 2026-11-14). The
  connection's handshake, `comline.handshake@3`, runs on it before the first call, with
  a Hello of one package and one protocol. That protocol is connection number
  0.
- **Why not inherit the parent's agreement.** It's tempting: the parent's
  handshake already agreed the schema that types the endpoint, and Mojo and
  FIDL skip a handshake per pipe or channel. But endpoints can be
  **forwarded**. An endpoint created between A and B, then sent on by B to C,
  connects A and C directly, and the OS moves it, so B is out of the path. A
  and C never agreed on anything, and **A can't tell** that its channel's
  other end changed hands. Detecting forwarding would take a first frame that
  may be a Hello or a call, and calls held until the check passes. Sending the
  creator's facts along would ship data where a cheap check that can fail
  does the job. A handshake on every child channel is correct whoever holds
  the endpoint, and needs nobody to know.
- **What it costs:** one round trip per child channel before its first call,
  with a small Hello. A design that creates many short-lived channels pays it
  each time.
- **The protocol field is constant.** Under `comline.call@4` a child channel's
  protocol is always 0: 2 bytes per frame spent on nothing. That's cheaper
  than an envelope of its own.
- **Outliving the parent.** A child channel is its own channel, with its own
  agreement, so it stays valid after the parent connection closes.

### Platform IPC envelopes

Each platform's IPC has its own message layout, so each is its own envelope,
often with its own format. Like a legacy packet system
([Packet dispatch](packet-dispatch/index.md#describing-legacy-protocols)), it's an
encoding a package names to talk to the platform's services, and its profile
describes it in Part 1's terms:

| Platform | Names the function | Names the protocol | Matches a reply | One-way | Handles | Errors |
| --- | --- | --- | --- | --- | --- | --- |
| **D-Bus** | by its member name | by its interface name, plus an object path | the reply's serial (`u32`) in the header | a `NO_REPLY_EXPECTED` flag | counted in the header (`UNIX_FDS`) | by error name |
| **Binder** (AIDL) | a transaction code, from declaration order unless stated | an interface token, per object | the reply comes back on the calling thread | `FLAG_ONEWAY` | objects and file descriptors in the parcel, listed by offset | in the reply parcel |
| **Mojo** | a method ordinal, from declaration order unless stated | per message pipe; an associated interface gets an id bound at run time | a request id (`u64`) | a flag: expects a response | with the message | in the response |
| **FIDL** over Zircon | a 64-bit hash of the method's fully qualified name | none: one protocol per channel | a transaction id (`u32`), 0 for one-way | transaction id 0 | with the message, up to 64 | in the response, as a result union |

They confirm two of Part 1's values in practice: D-Bus is the first real
`errors = by_name`, and Mojo's associated interfaces are `protocols =
by_binding`. They also need values Part 1 doesn't have (below).

### A shared-memory ring

`memory_ring@1` carries frames in its slots. `comline.call@4`'s frames fit
unchanged. The peer can write to a slot at any time, so a receiver copies a
frame out before checking it ([Zero copy](#zero-copy)).

Handles can't cross the ring, so a frame carrying handles goes over the side
channel, and two channels lose the order between them.

**Decided 2026-11-14: a marker in the ring.** A frame with handles is sent over
the side channel, and the ring holds a small marker in its place. A receiver
reading the ring stops at a marker until the matching frame has arrived on the
side channel, then carries on. Frames without handles, the common case, cost
nothing. (A sequence number on every frame was the alternative: simpler to
reason about, but bytes on every frame.)

### Facts IPC adds

To [Part 1](dependency-protocols/capabilities.md):

| Addition | Kind | Values | Needed by |
| --- | --- | --- | --- |
| `handles` | envelope fact | `none` (the envelope can't carry any) · `by_transport` (the transport ties them to the frame) · `counted` (the header counts them) · `indexed` (the frame lists where each one is) | every envelope over IPC; Comline's own state `by_transport`. **Adopted** into Part 1 (2026-11-14) |
| `handles_per_frame` | envelope limit | a number, for envelopes that count or list handles | D-Bus, Binder. **Adopted** into Part 1 (2026-11-14) |
| `calls = by_hash` | a new value | a hash of the function's qualified name | FIDL |
| `errors = in_result` | a new value | errors travel in the response's payload, not the frame | Binder, Mojo, FIDL |
| `correlation = synchronous` | a new value | a reply is matched by the calling thread | Binder |

One gap needs more than a value: **instances.** A D-Bus or Binder frame names
an *object* as well as its interface, so many objects serve the same
protocol on one connection. Comline has one provider per protocol per
connection. `remote P` endpoints cover most of the need, each object
being its own channel, but a platform envelope that addresses objects needs a
way to say so.

**D-Bus is the first platform envelope** (decided 2026-11-14). It brings
`errors = by_name`, `handles = counted` with a `handles_per_frame` limit, and
**instances**, through object paths. D-Bus comes after Comline to Comline is
proven over Unix sockets (decided 2026-12-26), and instances are the design it
needs: how a schema or a connection says which object a call addresses, and how
generated code serves several objects of one protocol.

## Who the peer is

The OS reports the peer: its process id, user and group (`SO_PEERCRED` on
Linux), its audit token (macOS), its uid (Android Binder), its token (Windows).
Unlike anything the peer sends, the peer can't forge it.

- **Reported, not claimed:** the transport puts the identity in the
  connection's state ([Connections](connections.md#per-connection-state-and-interceptors)),
  and handlers and interceptors read it there. In
  [Secure channels](secure-channels.md#security-layers) it's one credential
  kind, `OsPeer`, in the connection's stack of security layers.
- **A guarantee, when declared:** a protocol can require that a peer's identity
  is checked before any call is served. The check itself is an interceptor;
  what core guarantees is that the identity comes from the OS. Over a transport
  that reports none, such as `tcp@1`, the protocol is refused, as one with handles
  is.

## A peer that dies

A transport that reports a peer's exit closes the connection at once: every
waiting call fails with "peer gone", instead of each waiting for its timeout.

## Versions

Processes shipped together still skew: a partial update, an old helper
process still running. The handshake stays, and IPC transports make it cheap:
one message each way, on a connection that's often reused for the process's
whole life.

## Zero copy

A `memory` handle shares a region; reading a value **in place** in it needs a
memory layout both sides agree on byte for byte. That's the exact-layout format
in [Comline for systems software](systems-software.md#an-exact-layout-format).

**Decided 2026-12-26: a value is never checked in memory the peer can still
change.** The peer could change it after the check: text that was valid UTF-8
stops being so while a Rust `&str` still points at it. So:

| Memory | How it's read |
|---|---|
| **sealed against writing,** checked on arrival | typed values in place |
| **anything else** | as raw bytes, copied out before they're decoded or checked |

- **Reused buffers can't be sealed.** A driver, or its device, keeps writing to
  them, so they're the second kind. For a frame of pixels, raw bytes are what
  the client wants anyway.
- **On Linux,** `F_SEAL_WRITE` seals a `memfd` against all writing.
  `F_SEAL_FUTURE_WRITE` only stops new writers, and the sender's existing
  mapping keeps working: right for `memory(read)`, not enough to read typed
  values in place.
- **The size must be fixed too.** Reading a mapping past the end of a region
  the peer has shrunk raises `SIGBUS`, which kills the process by default, so a
  `memfd` is also sealed against shrinking (`F_SEAL_SHRINK`).

## Prior art

| System | What to learn |
|---|---|
| Chromium Mojo | an IDL with typed handles and endpoints (`pending_remote`, `pending_receiver`) |
| Android AIDL and HIDL, over Binder | IPC between apps, and HIDL for hardware layers: driver interfaces |
| Fuchsia FIDL, over Zircon channels | typed handles with rights; Fuchsia's drivers speak FIDL |
| D-Bus | a message bus, names and introspection |
| Windows COM and MIDL | interfaces across processes, with marshalling |
| Cap'n Proto | capabilities, and reading values in place |

## Open

- ~~**Handles**~~: decided, H2. The spellings (`file`, `memory`, `channel`,
  `remote P`, `receiver P`) are as proposed.
- ~~**Rights** on handles~~: decided, R2 ([above](#rights)). Open: what a handle
  allows when its type states no right.
- **Cancellation:** how a caller gives up a call and the provider learns of it
  ([above](#what-a-driver-needs)).
- **Events with no buffer:** the queue's limit, and what happens when it's full
  ([above](#calls-for-control-shared-memory-for-data)).
- **Which platform IPCs** get official profiles: D-Bus first (decided
  2026-11-14, [above](#facts-ipc-adds)), once Comline to Comline is proven over
  Unix sockets (decided 2026-12-26); the order after it is open.
- **A shared-memory ring** of Comline's own, and its side channel for peer
  death.
- **Requiring a peer identity check:** how a protocol states it.
- ~~**Who ties handles to a frame**~~: decided, the transport (T1)
  ([above](#who-ties-handles-to-a-frame)).
- ~~**Forwarded endpoints**~~: decided, every child channel starts with a
  handshake ([above](#channels-handed-over-in-a-call)).
- ~~**The ring's order**~~: decided, a marker in the ring
  ([above](#a-shared-memory-ring)).
- **Instances:** how a call addresses one of several objects serving a
  protocol. Needed for D-Bus, so it comes with it ([above](#facts-ipc-adds)).
