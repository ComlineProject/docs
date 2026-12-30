# Connections

Every protocol runs on a
[connection](../../guides/idl/protocol.md#calls-in-both-directions) unless it
picks the lockstep `comline.call@1` envelope, in which case it gets a
[client and server](client-and-server.md) instead. This page is the default
case in [What you use](index.md#what-you-use), and uses this schema:

```ids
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

The package gets one `serve`, taking a `Services` object with a field per
protocol the server provides. Every field is optional: leave one out to
[provide only some](#serving-a-subset).

### When they're generated

`Services`, `ClientServices`, `accept`, `serve` and `connect` are generated
when the package has one connection to serve, and left out otherwise. They're
left out when:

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
  the package emits counts.

When a package declares protocols but none is on a connection,
`comline generation` says so, and why.

### Using them

They're in `connection.ts`. In `lib` mode the package's `index.ts`
re-exports it, so import from the package; in `code` mode import from the
file, wherever you placed it. `Format` and `CONNECTION_IR_HASH` are in
`wire.ts`, which `connection.ts` re-exports.

```ts
// `lib` mode
import { connect, serve, snippet } from "my-package";

// `code` mode
// import { connect, serve } from "./generated/connection";
// import * as snippet from "./generated/snippet";

// The side that accepts: handshake, provide every protocol, serve until
// the peer leaves.
await serve(transport, { chat: chatImpl });

// The side that dials: handshake, provide the client's protocols, and call
// the server's through their senders.
const conn = await connect(transport, { events: eventsImpl });
const sent = await new snippet.ChatSender(conn).send({ n: 3 });
```

- **`accept(transport, services)`** returns the connection, already serving,
  so the server can call the client through it.
- **`ClientServices`** holds the protocols the dialling side provides
  (`@provider = Client` or `Multiple`). With none, there is no `ClientServices`
  and `connect` takes only the transport.
- **Field names** are the protocol's name in camelCase
  (`CharacterInventory` is `characterInventory`), prefixed with the namespace
  where two schemas declare a protocol of the same name.
- **The format** is the package's `Format`
  ([Envelope & wire format](envelope-and-format.md)); the envelope and
  handshake are the protocols'. When the protocols on connections disagree on
  either, no one connection carries them all, so these functions aren't
  generated and `comline generation` warns why.
- **A schema named `wire`** can't be used, since the package's `wire.ts` would
  overwrite it.

## Serving a subset

A side doesn't have to provide every protocol of its direction. Say `snippet.ids` also
declares `protocol Admin { function kick(user: u32); }`, which the server provides, and a
public server wants to serve `Chat` and nothing else. The fields of `Services` and `ClientServices` are optional,
so leave out the ones you don't provide:

```ts
// Every protocol provided, as before.
await serve(transport, { chat: chatImpl, admin: adminImpl });

// A subset: `Admin` left out.
await serve(transport, { chat: chatImpl });

// The dialling side the same way. `connect`'s services default to `{}`.
const conn = await connect(transport, { events: eventsImpl });
const bare = await connect(transport);
```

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
  the handshake didn't accept rejects with a `RuntimeError` of kind `unavailable`
  and sends nothing; its `unavailable` field names the protocol and function, and
  `refused` says why the peer refused it (`unknown_protocol` for one it didn't list).
- **Wired by hand,** `Connection.provide` throws `unavailable` for a protocol the
  handshake didn't accept ([by hand](#by-hand)).

With `comline.handshake@1`, `none` or JSON-RPC there is no Hello, so a subset means only
fewer dispatchers: nothing is negotiated and nothing is refused.

## What codegen emits

The entry points are in `connection.ts`, which opens with a comment saying, for
this package's protocols, what to implement, serve, dial and call:

```ts
// Generated by Comline
// For TypeScript 5.0 or later; verified up to 5.9.

/**
 * Where to start:
 *
 * - Implement what you provide: `Chat`, `Events` (in `./snippet.js`).
 * - Serve with `serve(transport, { chat })`; `accept(transport, { chat })` takes the same and hands back the connection.
 * - Dial with `connect(transport, { events })`.
 * - Call the other end with `new ChatSender(conn).send(…)`, on the connection `connect` returns or the peer a handler is given.
 *
 * What is marked internal is wire plumbing: exported for hand-written use, and not what
 * a user calls.
 */

import { CONNECTION_IR_HASH, Format } from "./wire.js";

/** The package's wire format and the digest of every schema in it, which every file of the package shares. */
export { CONNECTION_IR_HASH, Format } from "./wire.js";

/**
 * What the accepting side provides, a field per protocol: leave one out to not provide it.
 * The Hello lists the ones given, and the protocols the dialling side provides, which this side calls.
 */
export interface Services {
    chat?: ns_snippet.Chat;
}

/** What the dialling side provides, the same way: the Hello lists the ones given and the protocols the accepting side provides. */
export interface ClientServices {
    events?: ns_snippet.Events;
}

/**
 * The protocols the accepting side provides, as a Hello lists each, by their field in `Services`:
 *
 * - `chat`: 0 `snippet::Chat`, line 0.1.0: `send` 0
 *
 * @internal
 */
export const SERVICES_HELLO: Record<keyof Services, ProtocolEntry> = { /* … */ };

// CLIENT_SERVICES_HELLO, the same for `ClientServices`, also `@internal`.

/**
 * Provide each protocol `services` holds on `conn`: the peer's calls to them come here.
 * Except any the handshake didn't accept (one the peer refused): its calls can't come, so it's skipped.
 * @internal
 */
export function provideServices(conn: Connection, services: Services): void { /* … */ }

// provideClientServices, the same for `ClientServices`, also `@internal`.

export async function accept(transport: Transport, services: Services): Promise<Connection> {
    const agreed = handshake(providedEntries(SERVICES_HELLO, services), Object.values(CLIENT_SERVICES_HELLO));
    // Provided before the peer's first call is read, which can already be waiting.
    return await Connection.accept(transport, Format, CONNECTION_IR_HASH, new Call3Envelope(), agreed, (conn) => {
        conn.extensions.set(agreed.negotiated!);
        provideServices(conn, services);
    });
}

/** {@link accept}, then serve every call until the peer leaves. */
export async function serve(transport: Transport, services: Services): Promise<void> {
    await (await accept(transport, services)).closed;
}

export async function connect(transport: Transport, services: ClientServices = {}): Promise<Connection> { /* … */ }

// Also here, for the `comline.handshake@2` handshake: `negotiated` and `warnings`, which
// read what it agreed, and `@internal` `HELLO_HEADER` (the Hello up to its
// protocols) and `handshake(provided, called)`.
```

`wire.ts` holds what every file of the package shares:

```ts
/** The package's wire format (`wire.format`). */
export const Format: Codec = new PackedCodec();

/** Digest of every schema in the package — what a connection's handshake
*  checks, so both ends agree on each protocol's number. */
export const CONNECTION_IR_HASH = 0x4d934c4e06a6f038n;
```

Each protocol's file has its interface, its sender, and the plumbing:

```ts
// snippet.ts
export interface ChatSendParams {
    n: number;
}

/** @internal */
export const ChatSendParamsLayout: Layout = { struct: [["n", "u32"]] };

export interface Chat {
    send(peer: Peer, params: ChatSendParams): Promise<number>;
}

/** @internal */
export const CHAT_CALLS = ["send"] as const;

/** @internal */
export class ChatDispatcher implements Dispatch {
    /** This protocol's number on a connection. */
    static readonly PROTOCOL = 0;
    constructor(impl: Chat) { /* … */ }
    provideOn(conn: Connection): void { /* … */ }
    // …
}

/** Calls protocol `Chat` on the other end of a connection: the peer a `Connection` reaches, or the one a handler was given. */
export class ChatSender {
    constructor(peer: Peer) { /* … */ }

    async send(params: ChatSendParams): Promise<number> {
        checkCall(this.peer, ChatSender.PROTOCOL, 0, "snippet::Chat", "send");
        const env = await this.peer.call(ChatSender.PROTOCOL, { id: 0, name: "send" }, params, { layout: ChatSendParamsLayout });
        // …
    }
}

// Events, EventsDispatcher (PROTOCOL = 1) and EventsSender, the same way;
// `ping` is one-way, so `EventsSender.ping()` resolves to `void`.
```

`u32` is a `number`; a `u64` would be a `bigint`. The plumbing is exported, so
you can wire a connection [by hand](#by-hand), and `@internal`, so it isn't what
you call: the `…ParamsLayout` constants, the `…_CALLS` tables, the Hello entries
(`SERVICES_HELLO`, `CLIENT_SERVICES_HELLO`), and the
dispatchers (`provideServices` builds them, so you don't name one). With
`comline.call@2` and `comline.handshake@1`, the comment is the same, `accept` and `connect`
call `Connection.accept` and `Connection.connect` without an envelope or a
handshake of their own, and there is no `checkCall`.

It differs from a client and server in three ways:

- **Handlers take the peer first:** the other end of the connection the call
  came in on. Through it a handler calls back (`new EventsSender(peer)`),
  reads `peer.id`, and keeps data on the connection in its
  [extensions](extensions.md).
- **A sender replaces the client,** over anything that implements `Peer`: a
  `Connection`, or a handler's peer. A call with a deadline goes through
  `peer.call(…, { timeoutMs })` by hand: the generator doesn't read
  `@timeout_ms` yet.
- **`CONNECTION_IR_HASH`** covers every schema in the package. It also fixes
  each protocol's number (`ChatDispatcher.PROTOCOL`), its position among the
  package's protocols.

There's no `serveChat` helper: the package's `serve` serves them all. Protocols on
`comline.call@1` in the same package keep their `Client` and server, and so do
`jsonrpc@1` ones unless the package has a JSON-RPC protocol on a connection (see
[Over JSON-RPC](#over-json-rpc)).

## By hand

The package's functions are a few lines over the runtime's `Connection`,
which is also how to pick another codec for one connection. For the default
`comline.call@3` and `comline.handshake@2`, the package's `handshake()` is the handshake:

```ts
import { Connection, Call3Envelope } from "@comline/runtime";
import { CONNECTION_IR_HASH, Format } from "./generated/wire.js";
import { handshake, SERVICES_HELLO, CLIENT_SERVICES_HELLO } from "./generated/connection.js";

// The side that accepts provides `Chat` and calls `Events`: its Hello lists those two.
const agreed = handshake([SERVICES_HELLO.chat], [CLIENT_SERVICES_HELLO.events]);
const server = await Connection.accept(transport, Format, CONNECTION_IR_HASH, new Call3Envelope(), agreed, (conn) => {
    conn.extensions.set(agreed.negotiated!);
    new ChatDispatcher(chatImpl).provideOn(conn);
});

// The side that dials.
const dialled = handshake([CLIENT_SERVICES_HELLO.events], [SERVICES_HELLO.chat]);
const client = await Connection.connect(transport, Format, CONNECTION_IR_HASH, new Call3Envelope(), dialled, (conn) => {
    conn.extensions.set(dialled.negotiated!);
    new EventsDispatcher(eventsImpl).provideOn(conn);
});
const sent = await new ChatSender(client).send({ n: 3 });

// The server calls the client on its own.
await new EventsSender(server).shown({ n: 7 });
```

Provide in the function given last: it runs once the handshake is done, and before
the peer's first call is handled. That call can already be waiting by the time
`accept` or `connect` resolves, and with nothing provided yet it's answered with
a fault. A runtime from before the generator's 0.2.0 doesn't take that function,
and never runs it.

`handshake(provided, called)` builds the Hello from the entries of the protocols
this end provides and the ones it calls, so a connection wired by hand lists
what you tell it to. `Connection.provide`, and so `provideOn`, throws
`unavailable` for a protocol the `comline.handshake@2` handshake didn't accept, one this
end's Hello didn't list or the peer refused.
The package's `accept` and `connect` keep what `comline.handshake@2` agreed in the
connection's [extensions](extensions.md#what-the-generated-code-keeps-there), as the `conn.extensions.set(…)` lines do, for
`negotiated` and `warnings` to read and for each sender to check before it
calls. A connection opened without it has nothing to check against for calls,
and every call goes. With no Hello at all (`comline.handshake@1`, `none`), `provide` takes
any protocol. On `comline.call@2` and `comline.handshake@1` there's nothing to keep, and
the envelope and handshake are the defaults:
`Connection.accept(transport, Format, CONNECTION_IR_HASH, undefined, undefined, (conn) => …)`.

A connection starts reading as soon as its handshake is done, and `closed` resolves when
the transport closes. Calls still waiting then reject with a `transport`
error. A request to a protocol this side doesn't provide is answered with a
fault.

## Over JSON-RPC

A JSON-RPC protocol the client provides runs on a connection too, and then so
do the package's other JSON-RPC protocols
([the rules](../../guides/idl/protocol.md#json-rpc-on-a-connection)). Pass
`JsonRpcConnectionEnvelope` to both ends (the package's `serve` and `connect`
do, with a `JsonCodec`); the rest of this page is unchanged:

```ts
import { Connection, JsonCodec, JsonRpcConnectionEnvelope } from "@comline/runtime";

const server = await Connection.accept(transport, new JsonCodec(), CONNECTION_IR_HASH, new JsonRpcConnectionEnvelope(), undefined, (conn) => {
    new ChatDispatcher(chatImpl).provideOn(conn);
});
const client = await Connection.connect(transport, new JsonCodec(), CONNECTION_IR_HASH, new JsonRpcConnectionEnvelope(), undefined, (conn) => {
    new EventsDispatcher(eventsImpl).provideOn(conn);
});
```

- **Each call table holds method names:** `["send"]`, or under
  `method_names = qualified`, `["chat.Events/shown", "chat.Events/ping"]`.
  A request is routed to the provided protocol whose table has its method.
- **A one-way call is a notification,** sent with no `id`. A request without
  one gets no reply, even if its function returns a value.

A JSON-RPC protocol that stays off a connection keeps its client and server:
`serveRpc(impl, transport)` and `RpcClient.connect(transport)`, which encode
JSON over `JsonRpcEnvelope`.

## A handler calling back

```ts
const chatImpl: Chat = {
  async send(peer, { n }) {
    const shown = await new EventsSender(peer).shown({ n });
    return shown ? n : 0;
  },
};
```

The callback goes to the client that made this call, on the same connection.
To keep data for that client between its calls, such as a count of what it
sent or the address it dialled from, use the connection's
[extensions](extensions.md).

## Concurrency

- **Several calls can be in flight.** A reply goes to the call with its
  request id, so `Promise.all` over a sender's calls works. (On a lockstep
  `Client`, concurrent calls can take each other's replies.)
- **The peer's requests are handled one at a time, in order,** except while
  every running handler is waiting on a call to the peer. Then the next
  request starts, since it may be the nested call that handler needs.

## Without generated code

`conn.provide(protocol, dispatcher)` registers any `Dispatch`, and throws
`unavailable` for a protocol the `comline.handshake@2` handshake didn't accept. The
runtime exports `buildHello(header, provided, called)`, which makes a Hello of
the entries it is given (each protocol once, ascending by number), and
`accepts(conn, protocol)`, which says whether the handshake accepted one (it
does where there was no Hello). One that
needs the peer implements the optional `dispatchWith(kind, params, reply,
peer)`. `Peer` has `codec`, `id`, `extensions`, `call(protocol, call, params,
{ timeoutMs })` and `notify`. `Call2Envelope` is the default envelope; another
`ConnectionEnvelope`, such as `JsonRpcConnectionEnvelope`, can be passed to
`connect`, `accept` or `Connection.unverified`.
