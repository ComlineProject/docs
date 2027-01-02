<!--
---
icon: simple/rust
---
-->

# Rust

Support for rust is provided by the [Official Rust Generator](https://github.com/ComlineProject/comline-rust/) which is available in the CLI components by the name
of `comline/rust`

## Installing the generator

You can install the generator by doing `comline components add comline/rust`, which will install the latest rust generator

If you need a specific version you can install via `comline components add comline/rust --version 1.88`

## Context for this section

The examples on this page use this schema, generated in `lib` mode into a crate
named `my_package`:

```ids title="snippet.ids"
protocol Chat {
    function send(n: u32) -> u32;
}
```

## Other cases

| Case | Server | Client |
| --- | --- | --- |
| [Default](connections.md) | `serve(transport, Services { chat })` | `connect(transport)`, then `ChatSender::new(&mut conn)` |
| [Client provides protocols too](connections.md#serving-every-protocol) | `accept(transport, Services { chat })` | `connect(transport, ClientServices { events })` |
| [Async](connections.md#async) | as the default | `let handle = conn.handle()`, then `ChatAsyncSender::new(&handle)` |
| [Lockstep `comline.call@1`](lockstep-client-and-server.md) | `MailDispatcher(MyMail).serve(&mut transport)` | `MailClient::connect(transport)` |
| [By hand](connections.md#by-hand) | `Connection::accept_with(…)` | `Connection::connect_with(…)` |

## More

- **[Connections](connections.md)**: calls in both directions, serving a subset, async.

- **[Lockstep Client and Server](lockstep-client-and-server.md)**: one protocol per transport.

- **[Envelope & format](envelope-and-format.md)**: choosing a format and envelope.

- **[Sync, async & concurrency](concurrency.md)**: threads and async code.

- **[Application state](application-state.md)**: state on providers, many
  protocols, and calling the peer from anywhere over a blocking connection.
