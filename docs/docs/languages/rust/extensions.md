# Extensions

A connection's [extensions](../../guides/runtime/extensions.md) are a
`comline_runtime::connection::Extensions`: one value per type, owned by the
connection. This page shows how to reach them from a handler and how to fill
them before the connection serves. Examples use the schema from
[Connections](connections.md).

## The API

```rust
pub struct Extensions { /* … */ }

impl Extensions {
    pub fn insert<T: Send + 'static>(&mut self, value: T) -> Option<T>; // the old value of T
    pub fn get<T: 'static>(&self) -> Option<&T>;
    pub fn get_mut<T: 'static>(&mut self) -> Option<&mut T>;
    pub fn remove<T: 'static>(&mut self) -> Option<T>;
}
```

Values have to be `Send`, so an async connection's handlers can reach them
from any thread. Wrap each piece of data in a type of your own
(`struct PeerAddr(SocketAddr)`), so the type says what it is.

## In a handler

A handler's first argument is the peer, and `peer.extensions()` returns the
connection's extensions. `peer.id()` is the connection's `ConnectionId`,
unique within the process.

On a blocking `Connection`, the peer is `&mut impl Peer` and `extensions()`
returns `&mut Extensions`:

```rust title="chat_extensions.rs"
struct Sent(u32);

impl Chat for ChatImpl {
    fn send(&self, peer: &mut impl Peer, n: u32) -> Result<u32, Fault<ChatSendError>> {
        let sent = peer.extensions().get_mut::<Sent>().map(|s| { s.0 += 1; s.0 });
        let sent = sent.unwrap_or_else(|| { peer.extensions().insert(Sent(1)); 1 });
        Ok(sent)
    }
}
```

With [`async = true`](connections.md#async), the peer is `&impl AsyncPeer`,
and `extensions()` locks: it returns a `MutexGuard<'_, Extensions>`. Take
what you need and drop the guard before the next `.await`. The handler's
future must be `Send`, so holding the guard across an `.await` doesn't compile.

```rust
impl Chat for ChatImpl {
    async fn send(&self, peer: &impl AsyncPeer, n: u32) -> Result<u32, Fault<ChatSendError>> {
        let sent = {
            let mut extensions = peer.extensions();
            match extensions.get_mut::<Sent>() {
                Some(s) => { s.0 += 1; s.0 }
                None => { extensions.insert(Sent(1)); 1 }
            }
        }; // the guard drops here
        EventsAsyncSender::new(peer).shown(n).await.map_err(|_| Fault::Internal)?;
        Ok(sent)
    }
}
```

## Before the connection serves

The package's `accept` and `connect` return the connection before it handles
any request, so values stored then are there for the first call. The package's
`serve` doesn't let you do this, because it keeps the connection until the
peer leaves. Use `accept`, then serve it yourself.

The usual case is the peer's address, which the runtime doesn't record
([why](../../guides/runtime/extensions.md#seeding-a-connection)).

Blocking, a `Connection` handles requests only inside `serve`, `serve_one`, or
while one of its own calls waits for a reply:

```rust title="server.rs"
use std::net::{SocketAddr, TcpListener};
use comline_runtime::contract::{Peer, RuntimeError}; // Peer for Connection::extensions
use comline_runtime::transport::Tcp;

struct PeerAddr(SocketAddr);

let listener = TcpListener::bind("0.0.0.0:7000")?;
for stream in listener.incoming() {
    let stream = stream?;
    let addr = stream.peer_addr()?;
    std::thread::spawn(move || -> Result<(), RuntimeError> {
        let mut conn = accept(Tcp::new(stream), Services { chat: ChatImpl })?;
        conn.extensions().insert(PeerAddr(addr));
        conn.serve()
    });
}
```

Async, the connection handles requests only inside `run()`, so values stored
through its `handle()` before then are there for the first call:

```rust title="server.rs"
use comline_runtime::connection::{AsyncPeer, ConnectionOptions}; // AsyncPeer for handle().extensions()
use comline_runtime::transport::tokio::Tcp;

let listener = tokio::net::TcpListener::bind("0.0.0.0:7000").await?;
loop {
    let (stream, addr) = listener.accept().await?;
    tokio::spawn(async move {
        let conn = accept(Tcp::new(stream), Services { chat: ChatImpl }, ConnectionOptions::new()).await?;
        conn.handle().extensions().insert(PeerAddr(addr));
        conn.run().await
    });
}
```

In a handler:

```rust
let addr = peer.extensions().get::<PeerAddr>().map(|a| a.0);
```

`Tcp::stream()` returns the wrapped `TcpStream` too, if the address is easier
to read there.

## What the generated code keeps there

On [`comline.handshake@2`](../../reference/wire/handshakes/comline.handshake@2.md),
the package's `accept` and `connect` store what the handshake agreed under a
type of the generated code's own. The package's `negotiated(peer)`,
`warnings(peer)` and `unavailable(peer)` read it, and each sender checks it
before it calls. A connection opened by hand has no such value, so every call
goes ([By hand](connections.md#by-hand)).

## Without generated code

`Connection` implements `Peer`, so `conn.extensions()` works on it, and an
`AsyncConnection`'s `handle()` implements `AsyncPeer`. A dispatcher of your
own gets the peer in `Dispatch::dispatch_with` (blocking) or
`AsyncDispatch::dispatch` (async).

## Lockstep servers

A lockstep `Server` (`comline.call@1`) has no extensions, and its handlers
don't get a peer. Its provider
[does that job](../../guides/runtime/extensions.md#lockstep-servers): make
one per transport, and keep the peer's values in its fields. Handlers take
`&self`, so a field that changes during calls needs interior mutability (an
atomic, a `Cell`, a `Mutex`):

```rust
struct MailImpl {
    addr: SocketAddr,
    sent: AtomicU32,
}

impl Mail for MailImpl {
    fn send_message(&self, message: Message) -> Result<String, Fault<MailSendMessageError>> {
        let sent = self.sent.fetch_add(1, Ordering::Relaxed) + 1;
        Ok(format!("{sent} sent from {}", self.addr))
    }
    // …
}

let (stream, addr) = listener.accept()?;
MailDispatcher(MailImpl { addr, sent: AtomicU32::new(0) }).serve(&mut Tcp::new(stream))?;
```

`MailDispatcher::serve` takes the dispatcher by value, so each transport gets
its own. A `Server` you drive by hand with `serve_one` can serve several
transports in turn, and then they share its provider: give each transport its
own `Server` to keep their values apart.
