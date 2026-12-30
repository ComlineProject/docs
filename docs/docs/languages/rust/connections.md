# Connections

To be able to have multiple protocols running on a socket, to know that both ends are talking the same
protocols and that the protocol signatures are correct (through an handshake), Comline generates some
code that you can use.

Every protocol runs on a
[connection](../../guides/idl/protocol.md#calls-in-both-directions) unless it
picks the lockstep `comline.call@1` envelope, in which case it gets a
[client and server](client-and-server.md) instead.

For this page, lets presume the following snippet from here on
as context:

```ids title="snippet.ids"
protocol Chat {
    function send(n: u32) -> u32;
}

@provider = Client
protocol Events {
    function shown(n: u32) -> bool;
    function ping();
}
```

## Serving every protocol

The package gets one `serve`, with a `Services` struct holding a field per
protocol the server provides. Written as a struct literal, every field is
there, so leaving one out doesn't compile; to
[provide only some](#serving-a-subset), say so.

### When they're generated

Snippets like `Services`, `ClientServices`, `accept`, `serve` and `connect` are
generated when the package has one connection to serve, and left out otherwise.

They **aren't generated** when:

- **No protocol is on a connection.** That includes a package with no
  protocols at all. A protocol is on a connection when it uses `comline.call@3`
  (the default) or `comline.call@2`, or when the client provides it (`@provider = Client` or
  `Multiple`). A server-only protocol on `comline.call@1` isn't, so a package of
  only those has no `serve`. The same goes for JSON-RPC protocols, which count
  only once one JSON-RPC protocol in the package is client-provided; then they
  all do.
- **The protocols on connections disagree** on the envelope or the handshake.
  No one connection carries them all, and `comline generation` warns, naming
  both protocols. Each protocol still gets its own dispatcher and sender.
- **Only protocols from an external `std` are on a connection.** Only what
  the crate emits counts.

When a package declares protocols but none is on a connection,
`comline generation` says so, and why.

### Using them

They're at the crate root in `lib` mode, and in `connection.rs` beside the
schema files in `code` mode, so the path depends on where you mounted the
generated files. Mounted as the crate's own modules it's `crate::connection`;
under `mod generated;` it's `generated::connection`.

???+ note "Using the generated code"

    ```rust
    // `lib` mode
    use my_package::{connect, serve, ClientServices, Services};
    use my_package::snippet::ChatSender;

    // `code` mode, with the generated files as the crate's modules
    // use crate::connection::{connect, serve, ClientServices, Services};
    // use crate::snippet::ChatSender;

    // The side that accepts: handshake, provide every protocol, serve until
    // the peer leaves.
    serve(transport, Services { chat: ChatImpl })?;

    // The side that dials: handshake, provide the client's protocols, and call
    // the server's through their senders.
    let mut conn = connect(transport, ClientServices { events: EventsImpl::default() })?;
    let sent = ChatSender::new(&mut conn).send(3)?;
    ```

    - **`accept(transport, Services { .. })`** is `serve` without the serving: it
      returns the connection, for a server that calls the client first or serves
      one request at a time.
    - **`ClientServices`** holds the protocols the dialling side provides
      (`@provider = Client` or `Multiple`). With none, there is no `ClientServices`
      and `connect` takes only the transport.
    - **A subset** of either is [`Services::new().with_chat(..)`](#serving-a-subset),
      or the literal with `Absent` in the fields left out.
    - **Field names** are the protocol's name in snake case
      (`CharacterInventory` is `character_inventory`). Where two schemas declare
      a protocol of the same name, both are prefixed with their namespace.
    - **The format** is the package's `Format`
      ([Envelope & format](envelope-and-format.md)), and the envelope and
      handshake are the protocols'. When the protocols on connections disagree
      on either, no one connection carries them all, so these functions aren't
      generated and `comline generation` warns why.
    - **A schema named `connection`** can't be used in `code` mode, since the
      file would overwrite it.

## Serving a subset

A side doesn't have to provide every protocol of its direction. Say `snippet.ids` also
declares `protocol Admin { function kick(user: u32); }`, which the server provides, and a
public server wants to serve `Chat` and nothing else. Each field of `Services` and `ClientServices` is a
protocol's implementation, or `Absent` for one left out:

```rust
// Every protocol provided: the literal, as before.
serve(transport, Services { chat: ChatImpl, admin: AdminImpl })?;

// A subset: the same literal with `Absent` in the fields left out...
serve(transport, Services { chat: ChatImpl, admin: Absent })?;

// ...or start from nothing and add each protocol.
serve(transport, Services::new().with_chat(ChatImpl))?;

// The dialling side the same way.
let mut conn = connect(transport, ClientServices::new().with_events(EventsImpl::default()))?;
```

`Services::new()` provides nothing, and each `with_<field>` provides one more
(`with_chat`, `with_admin`). An implementation that doesn't implement the
protocol's trait is still a compile error naming it. `accept` and `async = true`
take a subset the same way.

A connection carries exactly what its Hello lists
([`comline.handshake@2`](../../reference/wire/handshakes/comline.handshake@2.md#what-an-ends-hello-lists)):

- **What the Hello lists.** Each end lists the protocols it provides, and every
  protocol of the other side, which it calls: the server lists what `Services`
  holds and every client-provided protocol, the dialling side what
  `ClientServices` holds and every server-provided one. A protocol both provide
  (`@provider = Multiple`) is listed once. The peer refuses a listed protocol it
  doesn't have (`unknown_protocol`), and a protocol an end leaves out of its Hello
  is not on the connection. Two ends that list different protocols still connect.
- **A refused protocol is skipped, not an error.** `accept` and `connect` provide
  only the protocols the handshake accepted. If a client written before `Admin`
  existed lists `Chat` alone, the server's `Admin` is refused, the connection
  still comes up, and `Chat` is served.
- **A call outside the connection fails locally.** A sender's call to a protocol
  the handshake didn't accept returns `RuntimeError::Unavailable` and writes
  nothing. Its `cause` says why: `PeerLacks` (the peer lacks the function as this
  end has it), `NotListed` (this end's Hello didn't list the protocol) or `Refused(reason)`
  (the protocol was refused, `Reason::UnknownProtocol` for one only this end
  has).
- **Wired by hand,** `provide_on` returns a `Result` and fails with `Unavailable`
  for a protocol the handshake didn't accept ([by hand](#by-hand)).

With `comline.handshake@1`, `none` or JSON-RPC there is no Hello, so a subset means only
fewer dispatchers: nothing is negotiated and nothing is refused.

## Watching a connection

An **observer** is told what a connection does as it happens: its handshake, each
frame, each call and what became of it, and the failures the runtime recovers from
without telling anyone, such as params that didn't decode. It's for logs, metrics
and debugging, and can't change what the connection does.

It's set before the connection opens, on the package's `builder`. `serve_on`,
`accept_on` and `connect_on` are `serve`, `accept` and `connect`, given that builder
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
failures. For anything else, implement `Observer`. This one prints how long each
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
- **In a release build it costs nothing without an observer:** the hooks aren't
  compiled in. With one, the cost is what the observer does, and reading the clock is
  usually most of it ([measurements](../../proposals/observing-connections.md)).

[Async connections](#watching-an-async-connection) take one the same way.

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

## What codegen emits

The entry points are in `connection.rs`, and open with a header that says, for
this package's protocols, what to implement, serve, dial and call:

```rust
// Generated by Comline
// For Rust 1.85.0 or later; verified up to 1.99.
//! The package's protocols share one connection: `comline.call@3` envelope, the `comline.handshake@2` handshake. To use it:
//!
//! - Implement the trait of each protocol the server provides: `snippet::Chat`.
//! - Implement the trait of each protocol the client provides: `snippet::Events`.
//! - Serve with [`serve`]`(transport, Services { chat: .. })`, which serves every call until the peer leaves. [`accept`] hands the connection back first, for a server that calls the client or serves one call at a time.
//! - Dial with [`connect`]`(transport, ClientServices { events: .. })`.
//! - Watch a connection, for logs or metrics, with an observer set before its handshake: [`connect_on`]`(builder(transport).observer(..), ClientServices { events: .. })`, and [`serve_on`] and [`accept_on`] the same way.
//! - To provide only some of a side's protocols, start from `Services::new().with_chat(..)` or `ClientServices::new().with_events(..)` and add each with its `with_` method, or write [`Absent`] in the fields left out. The `comline.handshake@2` handshake then lists what is provided and every protocol of the other side this end calls, and a protocol it doesn't list isn't on the connection.
//! - Call the server from the dialling side: `ChatSender::new(&mut conn).send(..)`.
//! - Call the client from the accepting side, on the connection [`accept`] returns or the peer a handler is given: `EventsSender::new(&mut conn).shown(..)`.
//!
//! [`Connection<T>`](Connection) names the connection over a transport `T`, written `Connection<Tcp>`; [`Format`] is the package's wire format.

/// The package's wire format (`wire.format`).
pub type Format = comline_runtime::format::Packed;

/// Digest of every schema in the package — what a connection's handshake
/// checks, so both ends agree on each protocol's number.
pub const CONNECTION_IR_HASH: u64 = 0x4d934c4e06a6f038;

/// The envelope the package's connection runs on (`comline.call@3`).
pub type Envelope = comline_runtime::contract::Call3Envelope;

/// The package's connection over the transport `T`: what [`accept`] and [`connect`]
/// return, written `Connection<Tcp>`: [`Format`] over [`Envelope`]. `O` is the
/// observer watching it: unless another is set, the runtime's
/// [`DefaultObserver`](comline_runtime::observe::DefaultObserver), which does nothing
/// in release builds.
pub type Connection<T, O = comline_runtime::observe::DefaultObserver> = comline_runtime::connection::Connection<T, Format, Envelope, O>;

/// A [`Connection`] before its handshake, to set an observer on: what [`builder`]
/// returns, and [`accept_on`], [`serve_on`] and [`connect_on`] open.
pub type ConnectionBuilder<T, O = comline_runtime::observe::DefaultObserver> = comline_runtime::connection::ConnectionBuilder<T, Format, Envelope, O>;

/// A protocol left out of [`Services`] or [`ClientServices`]: it isn't provided,
/// and the `comline.handshake@2` handshake doesn't list it unless this end calls it.
pub struct Absent;

/// What the accepting side provides: one field per protocol. Every field is a
/// protocol's implementation, or [`Absent`] to leave the protocol out;
/// `Services::new()` has them all absent, and `with_<field>` provides one.
pub struct Services<Chat> {
    pub chat: Chat,
}

impl Services<Absent> { pub fn new() -> Self { /* … */ } }

impl<Chat> Services<Chat> {
    pub fn with_chat<P: crate::snippet::Chat + 'static>(self, provider: P) -> Services<P> { /* … */ }
}

// ClientServices<Events>, the same for the protocols the dialling side provides.

pub fn builder<T: Transport>(transport: T) -> ConnectionBuilder<T> { /* … */ }

pub fn accept<T: Transport, Chat: ProvideSnippetChat>(transport: T, services: Services<Chat>) -> Result<Connection<T>, RuntimeError> {
    accept_on(builder(transport), services)
}

pub fn accept_on<T: Transport, O: Observer, Chat: ProvideSnippetChat>(builder: ConnectionBuilder<T, O>, services: Services<Chat>) -> Result<Connection<T, O>, RuntimeError> { /* … */ }

pub fn serve_on<T: Transport, O: Observer, Chat: ProvideSnippetChat>(builder: ConnectionBuilder<T, O>, services: Services<Chat>) -> Result<(), RuntimeError> {
    accept_on(builder, services)?.serve()
}

// `serve`, and `connect` and `connect_on`, the same way.

// Also here, for the `comline.handshake@2` handshake: its type, `Handshake`;
// `negotiated` and `warnings`, which read what it agreed; and `#[doc(hidden)]`
// `PACKAGE` (what a Hello says besides its protocols), a `P_<PATH>` entry for
// each protocol (here `P_SNIPPET_CHAT`) and `handshake(provided, called)`. `ProvideSnippetChat`
// is the hidden trait `Services` bounds a field by: implemented for `Absent`, and
// for whatever implements `Chat`.
```

Each protocol's file has its trait, its sender, and the plumbing:

```rust
// snippet.rs
pub const IR_HASH: u64 = 0x4d934c4e06a6f038;

#[doc(hidden)]
pub use crate::connection::{CONNECTION_IR_HASH, Format};

#[doc(hidden)]
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChatSendParams {
    pub n: u32,
}

pub trait Chat {
    fn send(&self, peer: &mut impl Peer, n: u32) -> Result<u32, Fault<ChatSendError>>;
}

#[doc(hidden)]
pub const CHAT_CALLS: &[&str] = &["send"];

#[doc(hidden)]
pub struct ChatDispatcher<S>(pub S);

impl<S: Chat> ChatDispatcher<S> {
    #[doc(hidden)]
    pub const PROTOCOL: ProtocolNumber = 0;

    /// Fails with `RuntimeError::Unavailable` when the connection ran a `comline.handshake@2`
    /// handshake that didn't accept this protocol: the Hello didn't list it, or the
    /// peer refused it. A connection opened without one accepts it.
    pub fn provide_on<T: Transport, W: WireFormat, F: ConnectionEnvelope, O: Observer>(self, conn: &mut Connection<T, W, F, O>) -> Result<(), RuntimeError>
    where S: 'static { conn.provide(Self::PROTOCOL, self) }
}

/// Calls protocol `Chat` on the other end of a connection: the peer a
/// `Connection` reaches, or the one a handler was given.
pub struct ChatSender<'p, P: Peer>(pub &'p mut P);

impl<'p, P: Peer> ChatSender<'p, P> {
    pub fn new(peer: &'p mut P) -> Self { /* … */ }

    pub fn send(&mut self, n: u32) -> Result<u32, CallError<ChatSendError>> {
        crate::connection::check_call(&mut *self.0, Self::PROTOCOL, 0)?;
        let (reply, fmt) = self.0.call(Self::PROTOCOL, Call::new(0, "send"), &ChatSendParams { n })?;
        // …
    }
}

// Events, EventsDispatcher (PROTOCOL = 1) and EventsSender, the same way;
// `ping` is one-way, so `EventsSender::ping` returns `Result<(), RuntimeError>`.
```

`Format` and `CONNECTION_IR_HASH` are defined once, in `connection.rs`; each
protocol file re-exports them. The plumbing is `pub`, so you can wire a
connection [by hand](#by-hand), and `#[doc(hidden)]`, so it isn't in rustdoc:
the `…Params` structs, the `…_CALLS` tables, the dispatchers (`Services` provides
them on the connection, so you don't name one) and their `PROTOCOL` numbers.
What rustdoc shows is the traits, the senders, `Services`, `ClientServices`,
`Absent`, `accept`, `serve`, `connect`, `builder` and the `_on` functions,
`Connection<T>`, `ConnectionBuilder<T>`, `Envelope` and `Format`. With
`comline.call@2` and `comline.handshake@1` the header is the same, and there is
nothing for the handshake: no `Handshake`, `negotiated` or `warnings`.

It differs from a client and server in three ways:

- **Handlers take the peer first:** the other end of the connection the call
  came in on. Through it a handler calls back (`EventsSender::new(peer)`),
  reads `peer.id()`, and keeps data on the connection in its
  [extensions](extensions.md).
- **A sender replaces the client.** `ChatSender` has one method per function,
  as `ChatClient` would, over anything that implements `Peer`: a
  `Connection`, or a handler's peer. Calls return `CallError` as a client's
  do; `@timeout_ms` applies; one-way functions return `Result<(), RuntimeError>`.
- **`CONNECTION_IR_HASH`** covers every schema in the package. It also fixes
  each protocol's number (`ChatDispatcher::PROTOCOL`), its position among the
  package's protocols.

Protocols on `comline.call@1` in the same package keep their `Client` and
`Server`, and so do `jsonrpc@1` ones unless the package has a JSON-RPC protocol
on a connection (see [Over JSON-RPC](#over-json-rpc)).

## By hand

`serve` is a few lines over the runtime's `Connection`, which is also how to
pick another format for one connection. For the default `comline.call@3` and
`comline.handshake@2`, the package's `handshake()` is the handshake, and `Call3Envelope`
the envelope:

```rust
use comline_runtime::contract::Call3Envelope;
use my_package::connection::{handshake, Format, CONNECTION_IR_HASH, P_SNIPPET_CHAT, P_SNIPPET_EVENTS};

// This end provides `Chat` and calls `Events`: its Hello lists those two.
let mut hs = handshake(&[P_SNIPPET_CHAT], &[P_SNIPPET_EVENTS])?;
let mut conn = comline_runtime::connection::Connection::accept_with(
    transport, Format::default(), Call3Envelope, &mut hs, CONNECTION_IR_HASH,
)?;
ChatDispatcher(ChatImpl).provide_on(&mut conn)?;
conn.serve()?;                              // until the transport closes
```

`handshake(provided, called)` builds the Hello from the `P_` entries of the
protocols this end provides and the ones it calls, so a connection wired by
hand lists what you tell it to. `provide_on` returns a `Result`: with
`comline.handshake@2` it fails with `RuntimeError::Unavailable` for a protocol the
handshake didn't accept, one this end's Hello didn't list or the peer refused.
The package's `accept` also keeps what `comline.handshake@2` agreed in the connection's
[extensions](extensions.md#what-the-generated-code-keeps-there), which `negotiated` and `warnings` read, and each
sender checks before it calls. Opened as above, a connection has nothing to
check against for calls, and every call goes. With no Hello at all
(`comline.handshake@1`, `none`), `provide_on` takes any protocol. On `comline.call@2` and `comline.handshake@1` the
connection is simpler, and `Connection::accept(transport, Format::default(),
CONNECTION_IR_HASH)` is all of it.

`serve_one()` handles a single frame instead, returning `Ok(false)` once the
transport has closed. Between frames, this side can call the client on its
own:

```rust
conn.serve_one()?;
EventsSender::new(&mut conn).shown(7)?;
```

The dialling side is `Connection::connect_with` with the same arguments. While
a call waits for its reply, the connection serves whatever the server sends
first, such as the `Events::shown` call its handler makes. A request to a
protocol this side doesn't provide is answered with a fault.

## Over JSON-RPC

A JSON-RPC protocol the client provides runs on a connection too, and then so
do the package's other JSON-RPC protocols
([the rules](../../guides/idl/protocol.md#json-rpc-on-a-connection)). The
package's `serve` and `connect` open the connection with `JsonRpcEnvelope` and
the `Json` format, and `connection.rs` names them:

```rust
/// The envelope the package's connection runs on (`jsonrpc@1`).
pub type Envelope = comline_runtime::envelope::JsonRpcEnvelope;

/// The package's connection over the transport `T`: what [`accept`] and [`connect`]
/// return, written `Connection<Tcp>`: JSON over [`Envelope`]. `O` is the
/// observer watching it: unless another is set, the runtime's
/// [`DefaultObserver`](comline_runtime::observe::DefaultObserver), which does nothing
/// in release builds.
pub type Connection<T, O = comline_runtime::observe::DefaultObserver> = comline_runtime::connection::Connection<T, comline_runtime::format::Json, Envelope, O>;
```

By hand, the rest of this page is unchanged:

```rust title="json_connection.rs"
use comline_runtime::format::Json;
use comline_runtime::envelope::JsonRpcEnvelope;
use comline_runtime::handshake::Handshake1;

let mut conn = Connection::accept_with(transport, Json::default(), JsonRpcEnvelope, &mut Handshake1, CONNECTION_IR_HASH)?;
// The dialling side:
let mut conn = Connection::connect_with(transport, Json::default(), JsonRpcEnvelope, &mut Handshake1, CONNECTION_IR_HASH)?;
```

An `AsyncConnection` opens with
`AsyncConnection::handshake(transport, Json, JsonRpcEnvelope, CONNECTION_IR_HASH)`.

- **Each call table holds method names:** `["send"]`, or under
  `method_names = qualified`, `["chat.Events/shown", "chat.Events/ping"]`.
  A request is routed to the provided protocol whose table has its method.
- **A one-way call is a notification,** sent with no `id`. A request without
  one gets no reply, even if its function returns a value.

A JSON-RPC protocol that stays off a connection keeps its `Client` and
`Server`: `RpcDispatcher(MyRpc).serve(&mut transport)` and
`RpcClient::connect(transport)`, which encode JSON.

## A handler calling back

```rust title="chat_callback.rs"
impl Chat for ChatImpl {
    fn send(&self, peer: &mut impl Peer, n: u32) -> Result<u32, Fault<ChatSendError>> {
        let shown = EventsSender::new(peer).shown(n).map_err(|_| Fault::Internal)?;
        Ok(if shown { n } else { 0 })
    }
}
```

The callback goes to the client that made this call, on the same connection.
To keep data for that client between its calls, such as a count of what it
sent or the address it dialled from, use the connection's
[extensions](extensions.md).

## Threads

A `Connection` is blocking and does one thing at a time. A request is
handled to the end before the next frame is read, and a call made while
serving finishes before the request that made it. To call the peer from
another task while the connection serves, generate for the async driver.

A `Connection` is also `!Send`: it stays on the thread that dialled or accepted
it, and can't sit behind an `Arc<Mutex<…>>` or in a `static`
([runtime#165](https://github.com/ComlineProject/runtime/issues/165)). To
call the peer from several threads, give the connection to one thread and send
it closures to run ([Calling the peer from
anywhere](application-state.md#calling-the-peer-from-anywhere)).

## Async

With `async = true` in [`comline.toml`](../../reference/package/user-configuration.md#async),
connection protocols are generated for the runtime's `AsyncConnection`
instead, on any executor. `Connection<T>` becomes `AsyncConnection<T, Format, Envelope>`:

```rust title="generated.rs"
pub trait Chat: Send + Sync + 'static {
    fn send(&self, peer: &impl AsyncPeer, n: u32) -> impl ::core::future::Future<Output = Result<u32, Fault<ChatSendError>>> + Send;
}

#[doc(hidden)]
pub struct ChatAsyncDispatcher<S>(pub S);       // PROTOCOL, provide_on(&mut AsyncConnection)

/// Calls protocol `Chat` on the other end of a connection: the peer an
/// `AsyncConnection`'s handle reaches, or the one a handler was given.
pub struct ChatAsyncSender<'p, P: AsyncPeer>(pub &'p P);
```

A handler is written as an `async fn`, and awaits its calls back:

```rust
impl Chat for ChatImpl {
    async fn send(&self, peer: &impl AsyncPeer, n: u32) -> Result<u32, Fault<ChatSendError>> {
        let shown = EventsAsyncSender::new(peer).shown(n).await.map_err(|_| Fault::Internal)?;
        // …
    }
}
```

The connection is a future the application spawns; its handles call the
peer from any task. The generated crate enables the runtime's `async`
feature; in `code` mode, the file names the feature to add.

The package's `serve`, `accept` and `connect` are `async` too, and take a
`ConnectionOptions` last. `accept` and `connect` return the connection not yet
running, so the caller can take a `handle()` before spawning it:

```rust
use comline_runtime::connection::ConnectionOptions;

let server = tokio::spawn(serve(acceptor, Services { chat: ChatImpl }, ConnectionOptions::new()));

// With a clock, the handshake has a deadline.
let options = ConnectionOptions::new().timer(comline_runtime::transport::tokio::timer());
let client = connect(dialler, ClientServices { events: EventsImpl::default() }, options).await?;
let to_server = client.handle();
tokio::spawn(client.run());

let sent = ChatAsyncSender::new(&to_server).send(3).await?;
```

Requests are handled in order, except while every running handler
waits on a call to the peer: the next one starts, as it may be that call's
nested request. `conn.concurrent(n)` lets several run at once. The options'
`timer` is also the clock `@timeout_ms` counts on. The runtime's `tokio`
feature adds TCP (`transport::tokio::Tcp`) and a timer.

Protocols that aren't on a connection keep their blocking `Client` and
`Server` either way.

### Watching an async connection

An async package has the same `builder`, `serve_on`, `accept_on` and `connect_on`
as a [blocking one](#watching-a-connection). They take no `options`: the builder has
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

### Sharing one connection across the app

To call the peer from anywhere in the application, keep the handle, not the
connection. `run()` takes the connection by value, and until it is spawned
nothing is sent. The handle is cheap to clone and usable from any task, so it
needs no `Mutex` or `Arc`:

```rust
use comline_runtime::connection::AsyncHandle;
use tokio::sync::OnceCell;

static CHAT: OnceCell<AsyncHandle<Format, Envelope>> = OnceCell::const_new();

pub async fn chat() -> Result<&'static AsyncHandle<Format, Envelope>, RuntimeError> {
    CHAT.get_or_try_init(|| async {
        let transport = Tcp::connect(&config().chat_address).await?;
        let conn = connect(transport, ClientServices { events: EventsImpl::default() }, Default::default()).await?;
        let handle = conn.handle();
        tokio::spawn(conn.run());
        Ok(handle)
    }).await
}
```

A sender only borrows the handle, so make one at each call:

```rust
let sent = ChatAsyncSender::new(chat().await?).send(3).await?;
```

Failing to set up the connection, whether over the config or DNS, is the
application's error, not the runtime's. Give it its own error type with
`From<RuntimeError>`, rather than reusing a `RuntimeError` variant to mean it.
A call returns `CallError<E>`, which already carries the runtime's errors
([Error handling](client-and-server.md#error-handling-two-layers)).

**When it drops.** Once `run()` ends (the peer closed, or the network failed),
every call on the handle returns `RuntimeError::Transport`, and the
`OnceCell` above keeps handing out that dead handle. To reconnect, keep the
handle somewhere it can be replaced, such as a `RwLock<Option<…>>`, and dial
again when a call fails with `Transport`, once for all the callers that saw it.

## Without generated code

`Connection::provide(protocol, dispatcher)` registers any `Dispatch`, and returns a `Result`: `Unavailable` for a protocol the `comline.handshake@2` handshake didn't accept. One
that needs the peer implements `Dispatch::dispatch_with`, whose default
calls `dispatch`. `Connection` implements `Peer`, whose `call`, `notify` and
`call_with_timeout` take the protocol number. Underneath, `connection::State`
is the I/O-free core: it encodes requests and replies, and turns frames
into `Event`s (a request, a reply, or a stale reply to an abandoned call).
