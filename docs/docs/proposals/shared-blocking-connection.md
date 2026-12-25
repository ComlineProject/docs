# Sharing a blocking connection

Status: **under discussion** · part 1 tracked in
[runtime#165](https://github.com/ComlineProject/runtime/issues/165), part 3 in
[docs#245](https://github.com/ComlineProject/docs/issues/245) · Builds on
[Connections](connections.md) · Relates to [runtime#146](https://github.com/ComlineProject/runtime/issues/146),
[runtime#147](https://github.com/ComlineProject/runtime/issues/147) and
[comline-rust#143](https://github.com/ComlineProject/comline-rust/issues/143)

**The question:** how several threads call the peer over one blocking
connection, without each application writing its own owner thread, request
enum and reply channels. The async driver already answers this with a
cloneable handle; the blocking `Connection` has no answer of its own.

## Where things stand

Checked against `runtime` `main` @ `7fefd61`:

- **A blocking `Connection` is `!Send`.** It stores its providers as
  `Box<dyn Provider<T, W, F>>` (`connection/blocking.rs`, `BoxedProvider`), with
  no `Send` bound, and `provide` takes any `D: Dispatch + 'static`. So it can't
  sit in an `Arc<Mutex<…>>` or a `static`, or move to another thread after
  `connect`. That holds for a client that provides nothing:

  ```text
  error[E0277]: `(dyn connection::blocking::Provider<Tcp, Packed, Call3Envelope> + 'static)` cannot be sent between threads safely
    = note: required for `std::sync::Mutex<Option<Connection<Tcp, Packed, Call3Envelope>>>` to implement `Sync`
  ```

- **The async driver's providers are `Send + Sync`** (`trait Provider<W, F>:
  Send + Sync` in `connection/asynchronous/driver.rs`, stored as
  `Arc<dyn Provider<W, F>>`). The two drivers disagree for no stated reason.
- **The guide says a `Mutex` works** for a few call sites
  ([Application state](../languages/rust/application-state.md#calling-the-peer-from-anywhere)).
  It does only within one thread; shared across threads, it doesn't compile.
- **The guide's answer for many threads is hand-written.** One thread owns the
  connection and serves a `Request` enum over `mpsc`: about 80 lines, plus a
  variant, a client method and two match arms per function the application
  calls.
- **A sender borrows its peer mutably** (`<Proto>Sender<'p, P: Peer>(&'p mut P)`),
  and `Peer::call` returns an `Outcome` that borrows the connection's receive
  buffer. Whatever shares a connection has to give each caller its own `&mut`
  and its own buffer.
- **Async has the shape this needs:** `conn.handle()`, cheap to clone, usable
  from any task, and `<Proto>AsyncSender::new(&handle)`
  ([Sharing one connection](../languages/rust/connections.md#sharing-one-connection-across-the-app)).
  comline-rust#143 proposes generating the wrapper around it.
- **The blocking `Tcp` used to stall every call by about 80 ms**
  ([runtime#134](https://github.com/ComlineProject/runtime/issues/134), fixed
  2026-12-19). It wrote each frame as two `write_all` calls and never set
  `TCP_NODELAY`, so Nagle's algorithm waited on the peer's 40 ms delayed ACK,
  once each way. It now sets `TCP_NODELAY` and writes a frame at once, so the
  options below aren't held back by it ([Performance](#performance)).

## Three parts

1. **Providers on a blocking connection are `Send`,** as on the async driver.
   A connection can then move to a thread and sit behind a lock.
2. **A blocking handle:** the runtime runs the connection on its own thread and
   hands out a `Clone + Send + Sync` handle, the blocking twin of `AsyncHandle`.
3. **The guide, now:** correct the `Mutex` sentence, and replace the
   per-function `Request` enum with a pattern that needs no code per function.

Part 3 works today and lands first. Part 1 is small and independent. Part 2
builds on part 1.

## 1. `Send` providers

Tracked in [runtime#165](https://github.com/ComlineProject/runtime/issues/165).

```rust
type BoxedProvider<T, W, F> = Box<dyn Provider<T, W, F> + Send>;

pub fn provide<D: Dispatch + Send + 'static>(&mut self, protocol: ProtocolNumber, dispatcher: D)
    -> Result<(), RuntimeError>;
```

- **`Connection<T>` is then `Send` whenever `T` is.** The blocking `Tcp` is.
- **What it costs:** a provider holding an `Rc` or a `RefCell` no longer
  compiles. That is a `breaking-change`, but the same provider already can't be
  served by the async driver, and the guide's providers keep shared state in
  `Arc<Mutex<…>>` ([State lives on the provider](../languages/rust/application-state.md#state-lives-on-the-provider)).
- **`no_std` is unaffected:** `Send` is in `core`.

`Sync` isn't needed here: the blocking connection calls a provider from the
thread that owns the connection, one request at a time.

## 2. A blocking handle

Behind the `std` feature:

```rust
let conn = bar::connect(Tcp::connect(addr)?)?;
let (handle, owner) = conn.spawn(); // BlockingHandle: Clone + Send + Sync
                                    // owner: JoinHandle<Result<(), RuntimeError>>

static ARTICLES: OnceLock<BlockingHandle<Format, Envelope>> = OnceLock::new();
ARTICLES.set(handle).ok();

// From any thread:
let n = ArticlesSender::new(&mut ARTICLES.get().unwrap().clone()).count()?;
```

- **One thread owns the connection.** `spawn` moves it there (part 1 makes
  that possible) and runs a loop that takes calls from a channel, runs each on
  the connection, and sends back the reply's bytes, owned.
- **The handle implements `Peer`.** Each clone keeps its own receive buffer, so
  the `Outcome` a call returns borrows the handle, not the connection. The
  generated senders work unchanged.
- **Calls run in order,** one at a time, as through a lock: one blocking
  connection does one thing at a time ([Threads](../languages/rust/connections.md#threads)).
  No caller holds anything while it waits.
- **It ends** when every handle is dropped (the channel closes) or on
  `handle.close()`. `owner` reports how, as
  [runtime#129](https://github.com/ComlineProject/runtime/issues/129) asks of
  the async driver.
- **The runtime starts a thread only when asked.** [Sync, async &
  concurrency](../languages/rust/concurrency.md) says nothing in the runtime
  spawns a thread or takes a lock. That stays true of everything except
  `spawn`, and the page says so.

What it replaces: the guide's owner thread, its `Request` enum and its reply
channels, in every application that calls the peer from more than one thread.

## 3. The guide, now

Tracked in [docs#245](https://github.com/ComlineProject/docs/issues/245).

On [Application state → Calling the peer from anywhere](../languages/rust/application-state.md#calling-the-peer-from-anywhere):

- **The `Mutex` sentence** says it works on one thread only, until part 1 lands.
- **The owner thread runs closures, not a `Request` enum.** The thread knows
  nothing about the protocol, so adding a function adds no code:

```rust
type Job = Box<dyn FnOnce(&mut Connection<Tcp>) + Send>;

static JOBS: OnceLock<Sender<Job>> = OnceLock::new();

pub fn init(addr: &str) {
    let addr = addr.to_owned();
    let (tx, rx) = mpsc::channel::<Job>();
    thread::spawn(move || {
        let mut conn = Tcp::connect(&addr).and_then(bar::connect).expect("can't reach the server");
        for job in rx {
            job(&mut conn);
        }
    });
    JOBS.set(tx).expect("init called twice");
}

pub fn articles<R: Send + 'static>(
    call: impl FnOnce(&mut ArticlesSender<'_, Connection<Tcp>>) -> R + Send + 'static,
) -> R {
    let (reply, rx) = mpsc::channel();
    let job: Job = Box::new(move |conn| {
        let _ = reply.send(call(&mut ArticlesSender::new(conn)));
    });
    JOBS.get().expect("init wasn't called").send(job).expect("connection thread ended");
    rx.recv().expect("connection thread ended")
}
```

```rust
articles(|a| a.send(article))?;
let n = articles(|a| a.count())?; // `?` here needs runtime#147
```

Built and run against `3d0c1b3`: three threads sent and counted over one TCP
connection. Arguments move into the closure, so it is `Send + 'static`; the
connection never leaves its thread, so part 1 isn't needed. The page keeps its
notes on reconnecting and on `send` not reporting delivery.

On [Connections → Threads](../languages/rust/connections.md#threads): say
outright that a `Connection` is `!Send`, not only where to go instead.

## Performance

Measured on `3d0c1b3`, before that fix, over localhost TCP: `count()` in a loop, 40,000 calls,
median of 3 runs, client and server sharing 4 cores. Calls per second, with the
median latency in brackets:

| Threads | Owner thread, `Request` enum | Owner thread, closures (part 3) | `thread_local!`, a connection each | Async, one connection |
|---|---|---|---|---|
| 1 | 14,800 (52 µs) | 15,400 (53 µs) | 24,000 (34 µs) | 26,300 (32 µs) |
| 4 | 21,100 (166 µs) | 20,300 (176 µs) | 67,700 (45 µs) | 69,900 (44 µs) |
| 16 | 19,600 (737 µs) | 19,600 (736 µs) | 72,700 (168 µs) | 99,600 (125 µs) |

All blocking columns set `TCP_NODELAY` by hand on both ends, which the runtime's
`Tcp` does itself since the fix. Without it, every blocking variant ran at
**12 calls/s (82 ms a call)**, against 26,000 for the async driver's tokio `Tcp`
(runtime#134). The table hasn't been measured again since, and writing a frame at
once may raise the blocking columns. Peak client memory was 3.5–4.8 MB
blocking and 4.4–5.6 MB async.

- **Closures cost nothing over the enum.** Part 3 is free.
- **The handoff to an owner thread costs about 20 µs a call** (52 µs against
  34 µs with one thread).
- **One blocking connection caps at about 20,000 calls/s,** however many
  threads call it, since calls run one at a time. At 16 threads the latency is
  queueing: about 16 × 45 µs. On a real network the cap is about 1 / RTT.
- **The async driver carries 3–5× more over one connection** by pipelining:
  several requests on the socket at once, replies matched by request id.

What this asks of part 2:

- **A handle as specified lands on the owner-thread columns.** It is about
  convenience, not speed, unless it pipelines ([Open](#open), question 5).
- **Encode and decode on the caller's thread.** The handle serializes params
  into bytes before handing them over and decodes the reply in its own buffer,
  so the owner thread only does I/O and encoding runs in parallel. The closure
  pattern can't do this: its closures run on the owner thread.
- **Reuse buffers.** `handle.clone()` at every call allocates a fresh receive
  buffer. A clone kept per thread, or a small pool in the handle, avoids it.

## Not covered

- **Concurrent handlers on a blocking connection.** Running several of the
  peer's requests at once is the async driver's job (`concurrent(n)`), and
  stays so. Pipelining this side's own calls is question 5.
- **`?` on call results:** runtime#147 (`Display` and `Error` for `CallError`,
  and `From<CallError<Infallible>> for RuntimeError`).
- **Requests lost at EOF on the async driver:** runtime#146.
- **Generated handles for async:** comline-rust#143. If it lands, part 2's
  handle should fit the same generated `Server` and `Client`.
- **Reconnecting.** A handle that redials needs a policy (when, how often,
  which calls to retry), a design of its own.

## Open

1. **`Send` always, or opt in?** A type parameter
   (`B: ?Sized = dyn Provider<…> + Send`) would keep `!Send` providers working,
   at the cost of one more parameter on `Connection`. The recommendation is
   always, matching the async driver, unless someone relies on a `!Send`
   provider today.
2. **How a sender takes a handle.** `ArticlesSender::new(&mut handle.clone())`
   works with no codegen change but reads badly. Senders that own their peer,
   as comline-rust#143 discusses for async, would give
   `ArticlesSender::new(handle.clone()).count()`.
3. **Serving between calls.** While no call is queued, the owner thread waits
   on its channel, so a request from the peer (`@provider = Client`) isn't read
   until the next call. Serving needs the thread to wait on the channel and the
   transport at once: a read timeout and a poll, or a second thread. The first
   version could be client-only.
4. **The name.** `blocking.rs` already has a `Handle<'a, …>`, the peer a
   handler receives. `BlockingHandle`, or `SharedConnection`?
5. **Pipelining on the owner thread.** `comline.call@2` matches replies by
   request id, so the owner thread could write every queued request before
   reading replies, and hand each reply to its caller by id. The handle would
   keep its API and approach the async column ([Performance](#performance)).
   It goes past "a blocking connection does one thing at a time": a request
   from the peer arriving between replies has to be served or queued, which
   ties it to question 3. It needs an envelope that correlates, so not
   `comline.call@1`.

## When accepted

- [Application state](../languages/rust/application-state.md#calling-the-peer-from-anywhere)
  shows `spawn` and the handle in place of the owner thread.
- [Connections → Threads](../languages/rust/connections.md#threads) and
  [Sync, async & concurrency](../languages/rust/concurrency.md) link to it, and
  the latter states the one place the runtime starts a thread.
- Parts 1 and 2 get a tracking issue in `runtime`.
