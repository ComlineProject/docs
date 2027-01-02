# Observing connections

Examples use the schema from [Connections](connections.md).

## Observers

An **observer** is told what a connection does as it happens: its handshake, each
frame, each call and what became of it, and the failures the runtime recovers from
without telling anyone, such as params that didn't decode. It's for logs, metrics
and debugging, and can't change what the connection does.

### Counting calls and bytes

An observer is set before the connection opens, on the package's `builder`.
`serve_on`, `accept_on` and `connect_on` are `serve`, `accept` and `connect`, given that builder
instead of a transport:

```rust
use comline_runtime::observe::Counter;
use my_package::{builder, connect_on, serve_on, ClientServices, Services};

// The dialling side: the connection owns its observer, and hands it back to read.
let services = ClientServices { events: EventsImpl::default() };
let mut conn = connect_on(builder(transport).observer(Counter::default()), services)?;
ChatSender::new(&mut conn).send(3)?;
println!("{} calls, {} replies", conn.observer().calls, conn.observer().replies);

// The accepting side: `serve_on` keeps the connection until it ends, so lend it
// the observer to read it afterwards.
let mut seen = Counter::default();
serve_on(builder(transport).observer(&mut seen), Services { chat: ChatImpl })?;
println!("{} requests, {} bytes in", seen.requests, seen.bytes_received);
```

`Counter` comes with the runtime and counts frames, bytes, calls, requests and
failures.

### Writing your own

For anything else, implement `Observer`. This one prints how long each
call took, and why one failed:

```rust title="latency.rs"
use std::collections::HashMap;
use std::time::Instant;

use comline_runtime::contract::ConnectionId;
use comline_runtime::observe::{Observation, Observer};

#[derive(Default)]
struct Latency {
    sent: HashMap<u64, Instant>,
}

impl Observer for Latency {
    fn observe(&mut self, _connection: ConnectionId, observation: &Observation<'_>) {
        match *observation {
            Observation::CallSent { request_id, one_way: false, .. } => {
                self.sent.insert(request_id, Instant::now());
            }
            Observation::ReplyReceived { request_id, .. } => {
                if let Some(sent) = self.sent.remove(&request_id) {
                    println!("call {request_id} took {:?}", sent.elapsed());
                }
            }
            Observation::CallFailed { request_id: Some(request_id), error } => {
                self.sent.remove(&request_id);
                eprintln!("call {request_id} failed: {error}");
            }
            // An async call whose future was dropped.
            Observation::CallAbandoned { request_id } => {
                self.sent.remove(&request_id);
            }
            _ => {}
        }
    }
}
```

- **The runtime reads no clock,** so an observer takes the time itself, as above.
- **Keep the `_` arm.** `Observation` gains kinds over time.
- **Frame contents are left out** unless the observer asks for them with
  `const PAYLOAD: bool = true;`. They hold whatever your calls carry, so think
  twice before logging them.

### On an async connection

An async package has the same `builder`, `serve_on`, `accept_on` and `connect_on`
as a [blocking one](#counting-calls-and-bytes). They take no `options`: the builder has
a method for each, or `.options(options)` for all of them.

```rust
use std::sync::{Arc, Mutex};
use comline_runtime::observe::Counter;

// The dialling side reads its observer through the handle.
let services = ClientServices { events: EventsImpl::default() };
let client = connect_on(builder(dialler).observer(Counter::default()), services).await?;
let to_server = client.handle();
tokio::spawn(client.run());
let calls = to_server.with_observer(|seen| seen.calls);

// `serve_on` keeps the connection, so share the observer to read it.
let seen = Arc::new(Mutex::new(Counter::default()));
tokio::spawn(serve_on(builder(acceptor).observer(seen.clone()), Services { chat: ChatImpl }));
let requests = seen.lock().unwrap().requests;
```

- **It must be `Send + 'static`,** as the connection may run on another thread, so
  it can't be lent with `&mut`.
- **Keep it short.** It runs under the connection's lock, and the connection's other
  callers wait for it. It must not call the connection, which would then wait for
  itself. Send anything slow, such as writing a file, to another task.
- **The handle's type names it:** `AsyncHandle<Format, Envelope, Counter>`.

### In debug builds

A connection that's given no observer has the runtime's default one in debug builds. It
does two things:

- **It prints failures that your program isn't told of,** one line each on stderr. Here a
  handler panicked, and only the caller got an error:

  ```text
  comline: connection 1, request 7 (protocol 2 function 5): its handler panicked
  ```

- **It lets you follow the program** with
  [`comline trace`](../../reference/tools/cli/index.md#following-a-program), without
  changing it:

  ```sh
  comline trace run -- cargo run
  ```

  The failures are shown there then, and not printed.

Any observer you set replaces it. `.observer(())` sets none.

### Following a running program

To follow a release build too, give its connections `FromEnv`. It's what the default is
made of, so in debug builds it does the same. In release builds it only records, and only
when the program is started by `comline trace run` or with `COMLINE_TRACE=1`:

```rust
use comline_runtime::observe::FromEnv;

serve_on(builder(transport).observer(FromEnv::new()), Services { chat: ChatImpl })?;
```

A connection can have an observer of yours as well, since a pair of observers is one:
`.observer((Latency::default(), FromEnv::new()))`.

### Lockstep clients and servers

A [lockstep](lockstep-client-and-server.md) server takes an observer with `observed`:

```rust
use comline_runtime::{observe::Counter, serve::Server};

let mut seen = Counter::default();
Server::new(MailDispatcher(MyMail), Format::default())
    .observed(&mut seen)
    .serve(&mut transport, IR_HASH)?;
```

A client is given one before it connects:

```rust
use comline_runtime::{
    client::Client, contract::Call1Envelope, handshake::Handshake1, observe::Counter,
};

let client = Client::builder(transport, Format::default(), Call1Envelope)
    .observer(Counter::default())
    .connect(&mut Handshake1, IR_HASH)?;

let mut mail = MailClient::new(client);
```

It's then read with `mail.0.observer()`.

## Recording a trace

Most programs don't need any code for this: [debug builds](#in-debug-builds) and
[`FromEnv`](#following-a-running-program) record when you ask for it. Open a
`LiveTrace` when you want to always record, or to choose what is kept.

Open one for the whole program, and give each connection a recording from it:

```rust
use comline_runtime::trace::LiveTrace;

let trace = LiveTrace::open()?;

// For each connection:
let builder = builder(transport).observer(trace.recording());
serve_on(builder, Services { chat: ChatImpl })?;
```

Keep `trace` around for as long as the program runs, since dropping it removes
the trace.

!!! note
    `LiveTrace` only exists on 64-bit Linux, so a program that uses it doesn't
    compile elsewhere. `FromEnv` compiles everywhere.

### When a trace can't be opened

`open` fails when there's no place for the trace, such as in a container without
`$XDG_RUNTIME_DIR`. To run without one then, use an `Option`:

```rust
let trace = LiveTrace::open().ok();
let builder = builder(transport).observer(trace.as_ref().map(LiveTrace::recording));
```

### Choosing what it keeps

`LiveTrace::builder()` has the settings, and `open()` comes last:

```rust
let trace = LiveTrace::builder().program("shop").everything().open()?;
```

| Setting | What it does |
| --- | --- |
| `program("shop")` | the name that `comline` shows, instead of the executable's |
| `everything()` | keeps every step, such as each frame, and not only calls and failures |
| `payloads()` | keeps everything, and what your calls carry, passwords and tokens included |
| `directory("/run/shop")` | where the trace goes, which should be in memory |
| `layout(…)` | how much it holds: 256 KiB for each CPU core unless set, for 16 cores at most |

## What it costs

**In a release build it costs nothing without an observer:** the hooks aren't
compiled in. With one, the cost is what the observer does, and reading the clock is
usually most of it ([measurements](../../proposals/observing-connections.md)).

## Reading the trace

With `comline trace`, as [Observing & tracing](../../guides/runtime/observing.md#watching-a-process)
shows.
