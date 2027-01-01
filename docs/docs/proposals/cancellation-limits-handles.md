# Cancellation, limits and handles

Status: **under discussion** · Builds on [Connections](connections.md),
[`comline.call@4`](dependency-protocols/comline.call@4.md) and [IPC](ipc.md) ·
Amends `comline.call@4`, which is accepted but not implemented (decided
2026-12-26) · Also decided 2026-12-26: one-way requests
[over the limit](#3-limits-on-unanswered-calls), and
[signalling handlers](#4-telling-the-handler) · The limits and the signal are
[built](#order-of-work)

**The question:** what has to change in how a call travels, before Comline
runs over IPC transports? Some of it changes the wire format or public
interfaces, so it costs least before `comline.call@4` and the first Unix
transport are built.

The first use IPC is meant for is a user-space driver serving other processes.
Such a server can't trust its clients. They crash, stop reading, or send more
than it can take, and none of that may harm the driver or its other clients.

## Where things stand

The async driver now has the [limits](#3-limits-on-unanswered-calls)
([runtime#226](https://github.com/ComlineProject/runtime/pull/226)) and the
[signal](#4-telling-the-handler)
([runtime#225](https://github.com/ComlineProject/runtime/pull/225)), on today's
envelopes. What's still missing:

- **A caller can give up, but only locally.** After a timeout or a dropped
  future, the provider goes on working on a call nobody waits for.
- **A fault says nothing.** A caller can't tell "try again" from "this
  failed".
- **A one-way request over the limit can be lost unseen.** `comline.call@2` and
  `@3` don't mark one-way requests, so the provider answers with a fault, which the
  caller ignores.
- **Only bytes travel.** Transports send and receive a frame's bytes, with no
  place for the [handles](ipc.md#handles) IPC needs.

## Summary

| | Proposed | Changes |
|---|---|---|
| [1](#1-cancelling-a-call) | A cancel frame, kind `03` | `comline.call@4` |
| [2](#2-why-a-call-faulted) | A reason in each fault: unspecified, busy or cancelled | `comline.call@4` |
| [3](#3-limits-on-unanswered-calls) | A limit on unanswered requests, by number and by bytes. Those past it are refused as busy | the runtimes |
| [4](#4-telling-the-handler) | One signal to a handler: its caller no longer waits | the async API |
| [5](#5-where-handles-travel) | Handles beside a frame's bytes, in a type the transport chooses | the transport interfaces and generated code |

`comline.call@4` says any other frame kind is malformed and ends the connection,
and that any change to it is `comline.call@5`. Since nobody has implemented it,
changing it now breaks nothing.
**Decided 2026-12-26:** it gains the cancel frame and the fault reasons.

## 1. Cancelling a call

A new frame, sent by the caller:

| Offset | Field | Bytes | Meaning |
|---|---|---|---|
| 0 | kind | `03` | cancel |
| 1 | protocol | `u16` LE | the request's connection number, as in a reply |
| 3 | request id | `u32` LE | the request the caller gives up on |

- **It's a request to stop, not a promise.** The provider may have finished
  already, or may not be able to stop.
- **A cancelled call is still answered, once:** with its result if it got that
  far, or a fault with the reason *cancelled*. Both ends then agree on which
  calls are unanswered, which the [limit](#3-limits-on-unanswered-calls) needs. The
  caller drops the reply as stale, as it drops a late reply today.
- **A request that hasn't started never runs.** It's answered as cancelled.
- **A cancel for a request that isn't waiting is ignored.** The reply and the
  cancel can cross on the way.
- **The runtime sends it,** when a call times out or its future is dropped.
  Applications don't have to.
- **A one-way call can't be cancelled.** It has no request id.

It only helps where the provider reads while a handler runs, which the async driver
does. A blocking connection reads the cancel once its handler has returned.

**The alternative** is a cancel function that each protocol declares for itself.
It needs no change to the envelope, but every protocol would invent its own, and
the runtime couldn't send it on a timeout.

## 2. Why a call faulted

A fault's outcome is `02` with nothing after it. It gains one byte:

| Reason | Meaning | What the caller knows |
|---|---|---|
| `00` unspecified | what a fault means today | nothing more |
| `01` busy | refused at a [limit](#3-limits-on-unanswered-calls) | **the handler never ran,** so repeating the call is safe |
| `02` cancelled | the caller gave up on it | the handler may have run in part |

A receiver takes a reason it doesn't know as *unspecified*, so reasons can be
added later without a new envelope.

**There's no "not allowed".** [Connections](connections.md#per-connection-state-and-interceptors)
decided on 2026-10-20 that a peer isn't told why an interceptor refused it, and
this keeps that. A peer that may not use a service at all is better refused
when it connects. A protocol that wants its callers to know declares an error
for it.

*Busy* tells the peer that this side is at its limit. That's the point of it, and
it says nothing about other peers, since the limit is per connection.

## 3. Limits on unanswered calls

A connection limits the peer's **unanswered requests**, by number and by total
bytes. A request counts from its arrival until its reply has been written to
the transport. So one limit covers both ways of filling memory: sending
requests faster than they're handled, and not reading the replies.

What happens at the limit:

| | Option | Trade-off |
|---|---|---|
| **L1** | stop reading from the transport | the transport itself then slows the peer down. But replies arrive on the same connection, so a handler waiting for one would wait forever |
| **L2** | refuse the request as [busy](#2-why-a-call-faulted), and keep reading | **recommended.** The caller learns at once, and no handler gets stuck |
| **L3** | end the connection | simple, but it punishes a caller that was only fast |

L2 leaves two cases with nobody to tell:

- **The peer doesn't read the refusals either.** They're small, but they add up.
  Past a second, fixed limit on unwritten bytes, the connection ends.
- **A one-way request over the limit** can't be refused, since it gets no reply.
  Dropping it silently would break what a reliable transport promises: a lost
  `release(buffer)` leaks a buffer, and neither end knows. **Decided 2026-12-26:**
  the connection ends, so that the loss is seen.

**This side's own queue** has a limit too. A call or notification past it returns
`RuntimeError::Busy`, which exists today for a connection with no room for more
waiting calls. The sender of an event then decides what to do with it: drop
it, merge it with the next, or wait.

The limits are settings of a connection with defaults, not part of the schema.
Peers don't exchange them.

**As built:** 1,024 requests or 64 MiB, whichever comes first, and the same for this
side's own queue. The connection ends past 1 MiB of refusals the peer hasn't read.

## 4. Telling the handler

What an async handler is given gets a future to await beside its own work:

```rust
select! {
    frame = device.next_frame() => Ok(frame),
    _ = peer.caller_gone() => { device.stop(); Err(Stopped) }
}
```

It completes when the caller **cancels** the call, when the **peer disconnects or
dies**, and when **this side closes** the connection. For the handler all three
mean the same: nobody is waiting for the answer. The first isn't built, since it needs
`comline.call@4`.

| | Option | Trade-off |
|---|---|---|
| **S1** | drop the handler's future, as many async servers do | nothing to write, but the handler stops at whichever `await` it had reached, perhaps with a device half set up |
| **S2** | a signal the handler may use | **decided 2026-12-26.** The handler decides how to stop. One that ignores it runs to its end |

S2 keeps what
[runtime#146](https://github.com/ComlineProject/runtime/issues/146) established:
a request the peer sent before it left still runs. A handler that waits forever and
ignores the signal still keeps its connection alive, so the guide has to say
to use it.

A blocking handler can't be told while it runs, because nothing reads the
connection meanwhile. A server that needs this uses the async driver.

## 5. Where handles travel

[IPC](ipc.md#who-ties-handles-to-a-frame) decided that handles travel beside a
frame's bytes, that the transport ties them to it, and that the bytes hold only their
indices. This is how that reaches the runtime's interfaces.

**The transport names its handle type:**

```rust
// Illustrative.
pub trait Transport {
    /// What travels beside a frame's bytes. A type with no values, for a
    /// transport that carries only bytes.
    type Handle;

    fn send(&mut self, frame: &[u8], handles: &mut Vec<Self::Handle>) -> Result<(), RuntimeError>;
    fn recv(&mut self, frame: &mut Vec<u8>, handles: &mut Vec<Self::Handle>) -> Result<(), RuntimeError>;
}
```

| | Option | Trade-off |
|---|---|---|
| **T-a** | a type each transport names, as above | **recommended.** Sending a handle over TCP doesn't compile. Every transport changes once, by a line or two |
| **T-b** | a second trait for transports with handles | existing transports stay as they are. But a connection has one receive path for all transports, and Rust can't pick the second trait there when it's implemented |
| **T-c** | the OS's own type everywhere (`OwnedFd`, `OwnedHandle`) | no new type parameter, but it ties the interface to an OS, while the runtime also builds without one |

- **Formats don't change.** Generated code takes a value's handles out into the
  list and encodes each as its index, a `u32`. `serde` and the formats only ever
  see the number. On arrival it does the reverse, and checks each handle's
  kind.
- **The in-process transport carries them too** (decided 2027-01-01). Its queues hold
  each frame's handles beside its bytes, so tests need
  [no socket](transports.md#handles-need-a-transport-that-carries-them).
- **Nothing leaks.** Handles are owned values, so the ones in a refused message are
  closed when the list is dropped.
- **Dispatch and replies carry the list too:** a request's handles reach the
  dispatcher, and a reply's go back with it. The async transports' frame becomes
  bytes and handles instead of a `Vec<u8>`.
- **The shared core stays out of it.** It works on bytes, and the host does the I/O,
  so the host keeps the handles. The one exception is stream mode, where the core
  reads the length prefix.

**`unix_stream@1` isn't TCP's framing over another socket.** IPC gives its length
prefix a handle count. [runtime#149](https://github.com/ComlineProject/runtime/issues/149)
makes TCP's framing generic over any byte stream, which TLS needs, but a plain
`Read + Write` can't pass file descriptors. A Unix socket used through it is a
byte stream without handles, and shouldn't be called `unix_stream@1`.

## Other envelopes

- **`comline.call@1` to `@3`** stay as they are. The limits work there too, but a
  refused caller sees a plain fault. The signal works for a peer that's gone, not
  for a cancelled call.
- **`jsonrpc@1`** has an error code and message for the reasons. LSP cancels with
  a `$/cancelRequest` notification. Whether `jsonrpc@1` adopts either is open.
- **[Capabilities](dependency-protocols/capabilities.md)** would state whether an
  envelope can cancel, and whether its faults carry a reason, so that code and
  tools can tell.

## Order of work

1. **Done:** the three fixes that need no design ([runtime#216](https://github.com/ComlineProject/runtime/issues/216),
   [#218](https://github.com/ComlineProject/runtime/issues/218) and
   [#219](https://github.com/ComlineProject/runtime/issues/219)).
2. **Done:** the limits and the signal, on today's envelopes.
3. `comline.call@4`, with cancel and reasons from its first version.
4. Handles in the transport interfaces, then `unix_stream@1`.

## Open

- **The default limits:** whether the ones built are right.
- **Whether every timeout sends a cancel,** or only when asked.
- **`jsonrpc@1`:** whether it gets reasons and cancelling.
- **How other languages express the handle type,** starting with TypeScript, where
  only Node and browsers have any.
- **Streams** are left out. If they come, flow control would need frames of its
  own, and so a new envelope version.
