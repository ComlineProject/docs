# `comline.trace@1`

Status: **accepted** (2026-12-27) · written and read by the Rust runtime and the CLI ·
the [program's name](#header) was added 2026-12-28 and isn't built yet · Specifies the trace
format of [Observing connections](observing-connections.md) · tracked in
[docs#242](https://github.com/ComlineProject/docs/issues/242)

`comline.trace@1` is how a process writes down what its connections did, for a
tool to read: afterwards, from a **file**, or while the process runs, from a
**region** of shared memory. Both hold the same records. It isn't part of the
wire: no peer ever receives it.

It's made for the side that writes. A record is a few whole words copied into
memory, with no text, no allocation and no system call. Whoever reads does the
rest.

## Basics

- **Every number is little-endian,** at a fixed width.
- **Everything is a multiple of 8 bytes long,** and starts at a multiple of 8 from
  the start of the file or region. Padding is zero.
- **A text is UTF-8,** with its length beside it and no terminator.
- **A field that has nothing to say is zero,** unless its table says otherwise.
- **What a reader doesn't know, it skips:** a record of an unknown kind, by its
  length; and bytes a record has after the fields listed here. A code it doesn't
  know, it shows as a number.

## Header

Both a file and a region start with it.

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | magic | 8 bytes | `43 4f 54 52 41 43 45 01`: `COTRACE`, then the format's version |
| 8 | length | `u32` | the header's, texts and padding included. The records of a file, or the [layout](#the-region) of a region, start here |
| 12 | flags | `u32` | bit 0: a region, not a file. Bit 1: it may hold payloads |
| 16 | process | `u32` | the process's id |
| 20 | clock | `u8` | which clock the times are from (below), then 3 zero bytes |
| 24 | clock id | 16 bytes | two traces with the same clock and the same id can be compared directly. Zero when unknown |
| 40 | ticks per second | `u64` | how fast the clock counts. Zero when unknown |
| 48 | clock at start | `u64` | the clock when the header was written |
| 56 | time at start | `u64` | the same moment, in nanoseconds since 1970 (UTC). Zero when unknown |
| 64 | runtime name length | `u16` | |
| 66 | runtime version length | `u16` | |
| 68 | program name length | `u16` | zero when unknown, then 2 zero bytes |
| 72 | runtime name, its version, then the program's name | text | |

| Clock | | Ticks | Clock id |
|---|---|---|---|
| `0` | none: only the order is known | | |
| `1` | the system's monotonic clock | nanoseconds | the boot's id, on Linux |
| `2` | the CPU's own counter | the CPU's | the boot's id, on Linux |
| `3` | a simulation's | as it says | the simulation's own |

**The CPU's counter** is cheapest to read, and its speed is often unknown when a
process starts. The header then says zero ticks per second, and a reader works it
out from two [`clock`](#about-the-trace) records far enough apart. A reader
following live on the same machine can read the counter itself.

**The program's name** is for people and for labels: the executable's file name unless
[another was set](observing-connections.md#several-programs-at-once). Several processes
can have the same one. Traces from before it was added have zero there, and readers
from before it skip it, since the header says how long it is.

**Flag bit 1 is a warning** for whoever is about to share the trace. A recorder
that keeps payloads sets it from the start.

## Records

Every record starts with the same 24 bytes:

| Offset | Field | Type | Meaning |
|---|---|---|---|
| 0 | length | `u32` | the whole record's, with this header and its padding |
| 4 | kind | `u8` | what it is |
| 5 | detail | `u8` | as its kind says |
| 6 | code | `u16` | as its kind says |
| 8 | time | `u64` | the clock's, or zero: the same as the last [`clock`](#about-the-trace) record before it |
| 16 | connection | `u64` | the id the runtime gave the connection, unique in the process. The first is 0; all ones means none |

**A zero time** is how a [host drains a batch](observing-connections.md#across-the-abi-a-buffer-the-host-drains):
it writes one `clock` record, then the bytes the core gave it, untouched.

The fields below start at offset 24. A kind keeps its number for good, and a
new one takes a free number.

**A file can end inside a record,** when the process died while writing it. A reader
keeps the records before that, and says the file was cut. A length that can't be,
under 24, not a multiple of 8 or past the file's end, is read the same way.

### About the trace

| Kind | Record | Detail | Fields |
|---|---|---|---|
| `01` | `clock`: what time it is | | time in nanoseconds since 1970 `u64`, zero when unknown |
| `02` | `connection`: what a connection speaks | bit 0: the package is known | [below](#connection) |
| `03` | `link`: what a connection runs over | how it's named | [below](#link) |
| `04` | `lost`: records are missing here | | their bytes `u64` |

A reader that saves what it follows writes `lost` where it was overtaken. A
recorder that writes its ring out ends with a `clock` record.

### What a connection did

One kind for each
[`Observation`](observing-connections.md#where-observations-come-from), and
`ended`, which the recorder adds itself.

| Kind | Record | Detail | Code | Fields |
|---|---|---|---|---|
| `10` | `handshake_done` | bit 0: protocols follow | | [below](#handshake_done) |
| `11` | `handshake_failed` | | | [error](#errors), 4 zero bytes |
| `12` | `frame` | `0` sent, `1` received | layer | the frame's length `u32`, bytes kept `u32`, then those bytes |
| `13` | `transport_failed` | bit 0: there's an OS error | layer | [error](#errors), OS error `i32` |
| `14` | `closed`, by the peer | | | |
| `15` | `encoding` a call starts | | | |
| `16` | `call_sent` | bit 0: the protocol is known; bit 1: one-way | protocol | request `u64`, function `u16`, 2 zero bytes, frame length `u32` |
| `17` | `reply_received` | [outcome](#outcomes) | error's ordinal | request `u64` |
| `18` | `call_failed` | bit 0: it had a request id | | request `u64`, [error](#errors), 4 zero bytes |
| `19` | `call_abandoned` | | | request `u64` |
| `1a` | `request_received` | bit 0: the protocol is known; bit 1: the function is | protocol | request `u64`, function `u16`, 6 zero bytes |
| `1b` | `handled` | [outcome](#outcomes) | error's ordinal | request `u64` |
| `1c` | `recovered` | [recovery](#recoveries) | | request `u64`, [error](#errors), length `u32` |
| `1d` | `stale_reply` | | | |
| `1e` | `frame_refused` | | | [error](#errors), 4 zero bytes |
| `1f` | `cut_off` | | | [error](#errors), 4 zero bytes |
| `20` | `ended`: this side is done with the connection | | | |

- **Request ids count separately in each direction.** `16` to `19` are about this
  side's calls, `1a` to `1c` about the peer's.
- **`jsonrpc@1` notifications have no id,** and are all request 0.
- **A frame may be kept in part.** Without payloads, "bytes kept" is zero. With them
  it can still be less than the frame's length, when a recorder cuts long frames.
- **Layer** is 0 for what the driver sees. It's reserved for
  [security layers](secure-channels.md#the-layer-stack), below which frames are
  encrypted.

### What only the host sees

Written by the host around the core's records, never by the core.

| Kind | Record | Fields |
|---|---|---|
| `40` | `socket_read` | bytes `u64` |
| `41` | `socket_written` | bytes `u64` |
| `42` | `handler_started` | request `u64` |
| `43` | `handler_done` | request `u64` |

A timeout has no kind of its own: a host that gives a call up writes
`call_failed` with the error `timeout`.

### `connection`

Written when the handshake starts, or by a host that opened the connection
without one and knows what it speaks.

| Offset | Field | Type |
|---|---|---|
| 24 | IR hash | `u64` |
| 32 | package id | 16 bytes |
| 48 | package version: major, minor, patch | 3 × `u32` |
| 60 | capabilities | `u32` |
| 64 | lengths of the four texts | 4 × `u16` |
| 72 | the handshake's name, the format's, the envelope's, and the version's pre-release | text |

**The package id and version find the schema,** in the project's own history or the
registry. **The IR hash checks it's the right one.** It can't find a schema by
itself: generated code passes a digest of all the package's schemas together,
under which nothing is stored. Without a package id, a tool can compare the hash
with the versions it has at hand.

### `link`

Names both ends of what carries the connection, so a tool can find the
[other end's trace](#two-ends-of-one-connection). Optional, and written at most
once for a connection.

The code is the length of one name in bytes. This side's name is at offset 24,
and the peer's follows it.

| Detail | Named by | A name is |
|---|---|---|
| `1` | socket addresses | 18 bytes: an IPv6 address, or an IPv4 one mapped into IPv6 (`::ffff:a.b.c.d`), in network order, then the port `u16` |
| `2` | processes | 4 bytes: the process id the OS reports `u32` |
| `3` | an id both ends know | **reserved.** One name instead of two. Nothing gives a connection such an id today; a later handshake could |

### `handshake_done`

| Offset | Field | Type |
|---|---|---|
| 24 | the peer's package version: major, minor, patch | 3 × `u32` |
| 36 | the pre-release's length | `u16` |
| 38 | how many protocols follow | `u16` |
| 40 | for each protocol: its number `u16`, state `u8`, [reason](../reference/wire/handshakes/comline.handshake@2.md#reason-codes) `u8` | 4 bytes each |
| | then the pre-release | text |

The state is `0` for accepted, `1` for accepted without some functions the peer
lacks, and `2` for refused. A reason on an accepted protocol is a warning.
Without detail bit 0, every field is zero.

## Codes

Stable: a code is never renumbered or reused.

### Outcomes

| Code | Outcome |
|---|---|
| `0` | none: a one-way call |
| `1` | ok |
| `2` | an error the schema declares, its ordinal in the record's code |
| `3` | a fault |

### Recoveries

The error and the length are zero where the table names none.

| Code | Recovery | With |
|---|---|---|
| `1` | the params were refused, and the handler didn't run | error |
| `2` | the handler's answer couldn't be sent | error |
| `3` | the handler panicked | |
| `4` | no such protocol or function here | |
| `5` | the reply was over the transport's limit | length |
| `6` | nested too deep | |
| `7` | too many requests unanswered | |

### Errors

An error is 4 bytes: its code `u8`, `a` `u8`, `b` `u16`.

| Code | Error | `a` | `b` |
|---|---|---|---|
| `1` | the transport failed | `1` closed by the peer, `2` closed by this side, `3` couldn't connect, `4` reset, `5` I/O | `1` connecting, `2` sending, `3` receiving |
| `2` | a value couldn't be encoded | [cause](#why-a-value-was-refused) | |
| `3` | a value couldn't be decoded | [cause](#why-a-value-was-refused) | |
| `4` | malformed call frame | | |
| `5` | timed out | | |
| `6` | unknown call | | |
| `7` | an error this side doesn't know | | its ordinal |
| `8` | the provider failed | | |
| `9` | the handshake was refused | `1` IR hash, `2` format, `3` envelope, `4` frames disagree, `5` malformed, `6` parameters, `7` other | |
| `10` | frame over the limit | | |
| `11` | too many calls waiting | | |
| `12` | frame larger than its buffer | | |
| `13` | over a bound of its type | `1` characters, `2` items, `3` depth | |
| `14` | a side refused the connection | [reason](../reference/wire/handshakes/comline.handshake@2.md#reason-codes) | `0` initiator, `1` responder |
| `15` | not available on this connection | `1` the peer lacks the function, `2` the protocol wasn't listed, `3` it was refused | the reason, for `3` |
| `16` | the peer couldn't read a request | | |

#### Why a value was refused

| Code | Cause |
|---|---|
| `1` | it ended too early |
| `2` | malformed |
| `3` | another type |
| `4` | a missing field |
| `5` | an unknown field or variant |
| `6` | not UTF-8 |
| `7` | bytes left over |
| `8` | the format can't express it |
| `9` | other |

## The region

A region is a [header](#header) with flag bit 0 set, then a layout, then one or
more **sections**. Each section has **one writer at a time**. Sections are how
[many connections](observing-connections.md#many-connections-in-one-process) share a
region: about one for each CPU core, each behind a lock, or one for each connection.

### Layout

At the offset the header's length gives:

| Offset | Field | Type |
|---|---|---|
| 0 | how many sections | `u32` |
| 4 | connection slots in each | `u32` |
| 8 | a slot's size | `u32` |
| 12 | counters in each | `u32` |
| 16 | a section's size | `u64` |
| 24 | a ring's size | `u64`, a power of two, at least 4096 |

The first section starts at the next multiple of 64, and the others follow
without a gap. None of these change while the region exists.

**The magic is written last,** once everything else is in place. A reader that
finds another value there tries again later.

### A section

Each part starts at a multiple of 64 from the section's start.

| Part | Holds |
|---|---|
| **Positions** | `written` `u64`; `oldest` `u64`; connections that got no slot `u64`; records too long for the ring `u64` |
| **Counters** | one `u64` each, [below](#counters) |
| **Slots** | what each open connection speaks |
| **Ring** | records |

### Counters

In this order. New ones are added at the end, and a reader uses as many as it
knows. They're never reset, so a region's total is the sum over its sections.

| | | | |
|---|---|---|---|
| 0 | handshakes failed | 6 | replies received |
| 1 | frames sent | 7 | calls failed or abandoned |
| 2 | frames received | 8 | requests received |
| 3 | bytes sent | 9 | recovered |
| 4 | bytes received | 10 | frames refused, stale replies and cut-offs |
| 5 | calls sent | 11 | transport failures |

They count everything, whatever records the recorder keeps. Frames that aren't kept
may only be added with their connection's next record, or when it ends.

### Slots

A slot starts with two numbers, then holds the connection's `connection` record,
and its `link` record if it has one.

| Offset | Field | Meaning |
|---|---|---|
| 0 | version `u64` | zero: never used. Odd: being written |
| 8 | closed at `u64` | all ones while the connection is open, then the value of `written` when it closed |
| 16 | the records | |

- **A reader** reads the version, copies the slot, and reads the version again. If
  it was odd or has changed, it starts over.
- **A slot is used again** once its connection is closed and `oldest` has passed
  "closed at": then no record of that connection is left.
- **When no slot is free,** or the records don't fit, the connection goes without.
  The section counts it, and its `connection` record goes in the ring instead. Once
  that's overwritten, tools show the connection by its numbers.

### The ring

`written` and `oldest` count bytes since the section was made. They only grow, and
always lie between two records. A record at position `p` starts at `p` modulo the
ring's size, and may continue at the ring's start.

**To write** a record:

1. While it doesn't fit, move `oldest` past the record it points at.
2. Release fence.
3. Write the record's words.
4. Store `written`, past the record, with release ordering.

**To read** from position `p`, at first `oldest`:

1. Load `written` with acquire ordering.
2. Copy the words from `p` to it.
3. Acquire fence, then load `oldest`.
4. If `oldest` has passed `p`, the bytes between them are lost: drop them from the
   copy, and go on from `oldest`.
5. Read the records in what's left of the copy.

Every word is an atomic 8-byte load or store, relaxed where nothing else is said.

- **A record longer than the ring** isn't written, but counted.
- **Neither side trusts a length it read.** One that's under 24, not a multiple of 8
  or longer than what's left would send it out of bounds or round forever. A
  reader gives the section up. The writer sets `oldest` to `written`, which
  empties the ring.
- **After a crash** the region reads as before: the record being written was never
  counted in `written`.

The steps were checked with a model that interleaves a writer and a reader word by
word at random: 44,000 runs, 3.2 million records read, none torn and every lost
byte counted. Moving `oldest` after writing instead of before is caught in nine
runs of ten. The model doesn't check the memory orderings.

### Writing it out

To keep a region or a ring as a file: the header with flag bit 0 clear, the
records of every slot that was used, the ring's records from `oldest` to `written`, and
a `clock` record. With several sections, their records are merged by time.

## Two ends of one connection

A tool holding two traces pairs connection A of one with connection B of the
other when:

- their links have the same detail, and **each one's own name is the other's
  peer;** and
- both were open **at the same time.**

If more than one fits, the tool says so and pairs none of them.

| Between | Paired |
|---|---|
| two processes, over TCP | yes |
| the same, through NAT, a proxy or some container networks | no: each end sees other addresses |
| two processes with one Unix socket between them | yes |
| two processes with several | no: they can't be told apart |
| processes in different pid namespaces | no: the ids don't match |

**Laying them side by side** needs a clock both know. With the same clock and clock
id, times compare directly. Otherwise the headers' wall clocks line them up, no
better than the two machines' clocks agree.

## Privacy

- **Without payloads,** a trace still holds addresses, process ids, package
  ids, the program's name, sizes and times. It's not anonymous.
- **With payloads,** it holds everything the calls carried. Flag bit 1 says so.

## Size

By default a recorder keeps a call's start and end. That's 72 bytes at each end:
40 for the request and 32 for the reply. A ring of 1 MiB holds the last 14,500
calls. Recording everything takes 160 bytes a
call at the caller and 136 at the provider.

## An example

A call to function 3 of protocol 0, request 42, whose frame is 21 bytes, sent on
connection 0 at 1,000,000 ns:

```text
28 00 00 00 16 01 00 00   length 40, call_sent, protocol known, protocol 0
40 42 0f 00 00 00 00 00   time
00 00 00 00 00 00 00 00   connection 0
2a 00 00 00 00 00 00 00   request 42
03 00 00 00 15 00 00 00   function 3, frame length 21
```

Its reply, 12 µs later:

```text
20 00 00 00 17 01 00 00   length 32, reply_received, ok
20 71 0f 00 00 00 00 00   time
00 00 00 00 00 00 00 00   connection 0
2a 00 00 00 00 00 00 00   request 42
```

## What the runtime has to add

Tracked in [runtime#240](https://github.com/ComlineProject/runtime/issues/240).
The runtime's observations fill every record but **`link`:** nothing reports a
socket's addresses or the peer's process id. The transport knows them, as it knows
the OS error number
([`os_error`](observing-connections.md#failures-codes-and-facts-not-text)), so it
could offer them the same way. Until then, a connection has no `link`.

Only `comline.handshake@2` carries the package's id and version. Over another
handshake, or none, a connection's schema is found by comparing hashes with the
versions at hand.

`ended` needs nothing from the runtime. A connection owns its observer and drops it
when this side is done (an async one, with its last handle), so a recorder that several connections share gives each a
handle of its own, and the handle writes `ended` when it's dropped. A lockstep
`Server` keeps its observer from one connection to the next, so there the handle
also writes it when it sees a new connection.

## Alternatives considered

| Alternative | Why not |
|---|---|
| An id in the handshake, to pair two ends | changes the wire, for what addresses mostly do already. `link` has room for one |
| Shorter records, with varints or time differences | more work for each record, in the process being watched. A tool can compress a file |
| Records of one fixed size | payloads and names don't fit one |
| Text in records | the same words repeated each time; tools hold them once per code |
| CTF, or Perfetto's own format, as the recorded form | made for tracing in general: Comline's ids, outcomes and facts would be loose fields, and the core would have to write their framing. The CLI converts |

## Decided in review

- **A slot is 256 bytes** unless the host asks for another size. That fits the
  official names with room to spare. A third party's long ones may not fit.
- **A recorder that keeps payloads cuts long frames** by default, so one large
  frame can't push out the rest of the history: at 4096 bytes, or a quarter of a
  small ring, unless the host asks for another length.

## Next

[Cases](https://github.com/ComlineProject/specification/tree/main/trace) in the
specification hold the core's writer, the TypeScript binding and the CLI's reader
to the same bytes: every kind of record and every error, headers, whole files, the
ring, and regions. This page moves to the reference once the core writes the
format.
