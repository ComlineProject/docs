<!--
---
icon: simple/rust
---
-->

# Rust

The examples on this page use this schema, generated in `lib` mode into a crate
named `my_package`:

```ids title="snippet.ids"
protocol Chat {
    function send(n: u32) -> u32;
}
```

## Add the runtime

The runtime isn't on crates.io yet, so depend on it by git rev. The generated
`Cargo.toml` already has the right pin.

```toml title="Cargo.toml"
[dependencies]
comline-runtime = { git = "https://github.com/ComlineProject/runtime", rev = "…" }
```

## Use as a client

```rust
use comline_runtime::transport::Tcp;
use my_package::connect;
use my_package::snippet::ChatSender;

let mut conn = connect(Tcp::connect("127.0.0.1:7000")?)?;
let reply = ChatSender::new(&mut conn).send(3)?;
```

## Use as a server

```rust
use comline_runtime::contract::{Fault, Peer};
use comline_runtime::transport::Tcp;
use my_package::{serve, Services};
use my_package::snippet::{Chat, ChatSendError};

struct ChatImpl;

impl Chat for ChatImpl {
    fn send(&self, _peer: &mut impl Peer, n: u32) -> Result<u32, Fault<ChatSendError>> {
        Ok(n * 2)
    }
}

let (stream, _) = std::net::TcpListener::bind("127.0.0.1:7000")?.accept()?;
serve(Tcp::new(stream), Services { chat: ChatImpl })?;
```

## Other cases

| Case | Server | Client |
|---|---|---|
| [Default](connections.md) | `serve(transport, Services { chat })` | `connect(transport)`, then `ChatSender::new(&mut conn)` |
| [Client provides protocols too](connections.md#serving-every-protocol) | `accept(transport, Services { chat })` | `connect(transport, ClientServices { events })` |
| [Async](connections.md#async) | as the default | `let handle = conn.handle()`, then `ChatAsyncSender::new(&handle)` |
| [Lockstep `comline.call@1`](client-and-server.md) | `MailDispatcher(MyMail).serve(&mut transport)` | `MailClient::connect(transport)` |
| [JSON-RPC](connections.md#over-json-rpc) | `RpcDispatcher(MyRpc).serve(&mut transport)` | `RpcClient::connect(transport)` |
| [By hand](connections.md#by-hand) | `Connection::accept_with(…)` | `Connection::connect_with(…)` |

## More

- **[Connections](connections.md)**: calls in both directions, serving a subset, async.
- **[Lockstep `comline.call@1`](client-and-server.md)**: one protocol per transport.
- **[Envelope & format](envelope-and-format.md)**: choosing a format and envelope.
- **[Sync, async & concurrency](concurrency.md)**: threads and async code.
- **[Application state](application-state.md)**: state on providers, many
  protocols, and calling the peer from anywhere over a blocking connection.
