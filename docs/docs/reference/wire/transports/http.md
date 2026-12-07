# HTTP

Requests and responses, with no lasting connection. Each Comline call would be
one HTTP request carrying its frame, answered by one response carrying the
reply. That fits a plain client and server, but not the rest of what Comline
assumes about a connection.

## Facts

| | |
|---|---|
| Boundaries | request and response bodies |
| Delivery | reliable per request; separate requests may arrive in any order |
| Largest frame | the body limits of the server and of every proxy in between |
| Either end sends | **no:** only the client starts an exchange |
| End | none: every request stands alone |

## Comline's features

- **No calls in both directions.** The server can't start a request, so
  protocols with `@provider = Client` don't work, and a handler can't call
  the client back. Use a [WebSocket](websocket.md) for those.
- **No handshake.** A Comline handshake runs once per connection, and HTTP
  requests share none that the application can see: consecutive requests may
  reach different servers behind a load balancer. Only the `none` handshake
  fits today ([docs#210](https://github.com/ComlineProject/docs/issues/210)).
- **One-way calls** still get an HTTP response; the transport answers with an
  empty one and Comline sends no reply frame.
- **A failed request** leaves the call's outcome unknown, as a timeout does: it
  may or may not have run.
- **The request id is redundant**, since a response always answers its own
  request, but it's still sent.

## Framing and the frame limit

No prefix: each body is one frame. Set `max_frame` to the smallest body limit
on the path.

## Security

Use HTTPS. Authentication, such as a bearer token, goes in HTTP headers, which
the transport sets and Comline doesn't see.

## In each runtime

None ships. JSON-RPC over HTTP, with
[`jsonrpc@1`](../envelopes/index.md) and `json@1`, is the most common way to
offer an HTTP API, and needs no handshake.
