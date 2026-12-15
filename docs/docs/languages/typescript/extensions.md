# Extensions

A connection's [extensions](../../guides/runtime/extensions.md) are an
`Extensions` from `@comline/runtime`: one value per class, owned by the
connection. This page shows how to reach them from a handler and how to fill
them from the accepting side. Examples use the schema from
[Connections](connections.md).

## The API

```ts
class Extensions {
  set<T extends object>(value: T): T | undefined;  // keyed by value.constructor; returns the old one
  get<T>(type: abstract new (...args: never[]) => T): T | undefined;
  delete<T>(type: abstract new (...args: never[]) => T): T | undefined;
}
```

The key is the value's class, so values have to be class instances. A plain
object or a string would all share one key (`Object`, `String`). Give each
piece of data a class of its own:

```ts
class PeerAddr {
  constructor(readonly host: string, readonly port: number) {}
}
```

## In a handler

A handler's first argument is the peer, and `peer.extensions` is the
connection's extensions. `peer.id` is the connection's id, unique within the
process.

```ts title="chat.ts"
class Sent {
  constructor(public count: number) {}
}

const chatImpl: Chat = {
  async send(peer, { n }) {
    const sent = peer.extensions.get(Sent) ?? new Sent(0);
    sent.count++;
    peer.extensions.set(sent);
    return sent.count;
  },
};
```

## From the accepting side

The usual case is the peer's address, which the runtime doesn't record
([why](../../guides/runtime/extensions.md#seeding-a-connection)). The
TypeScript runtime ships no TCP transport, so your transport wraps the socket
and can keep its address ([TCP](../../reference/wire/transports/tcp.md)).

The package's `accept` returns a connection that is **already serving**.
Store values straight after `await accept(…)`, with no other `await` in
between:

```ts title="server.ts"
import { createServer } from "node:net";
import { accept } from "./generated/connection.js";
import { SocketTransport } from "./socket-transport.js"; // yours, over net.Socket

createServer(async (socket) => {
  const conn = await accept(new SocketTransport(socket), { chat: chatImpl });
  conn.extensions.set(new PeerAddr(socket.remoteAddress!, socket.remotePort!));
  await conn.closed;
}).listen(7000);
```

A peer sends its first call only after the handshake has answered it, and
over a socket that call arrives on a later turn of the event loop. Code that
runs right after `accept` resolves runs before that turn, so the value is in
place for the first call. An `await` in between gives up that guarantee.

In a handler:

```ts
const addr = peer.extensions.get(PeerAddr);
```

When a value is known before the connection exists and never changes, you can
also give it to the provider instead: make the handlers per connection
(`{ chat: makeChat(addr) }`) and close over it.

## What the generated code keeps there

On [`comline.handshake@2`](../../reference/wire/handshakes/comline.handshake@2.md),
the package's `accept` and `connect` store what the handshake agreed as a
`Negotiated`. The package's `negotiated(peer)` reads it, and each sender
checks it before it calls. Opening a connection by hand, you store it yourself
([By hand](connections.md#by-hand)).

## Without generated code

`Connection` and a handler's peer both implement `Peer`, which has
`extensions`. A dispatcher of your own gets the peer in `dispatchWith(kind,
params, reply, peer)`.

## Lockstep servers

A lockstep server (`comline.call@1`) has no extensions, and its handlers
don't get a peer. Its provider
[does that job](../../guides/runtime/extensions.md#lockstep-servers): make
one per transport, and keep the peer's values in its fields.

```ts
class MyMail implements Mail {
  private sent = 0;
  constructor(private readonly addr: string) {}

  async send_message(params: MailSendMessageParams): Promise<string> {
    this.sent++;
    return `${this.sent} sent from ${this.addr}`;
  }
  async fetch_inbox(): Promise<Message[]> { return []; }
}

createServer((socket) => {
  void serveMail(new MyMail(socket.remoteAddress!), new SocketTransport(socket));
}).listen(7000);
```
