# WebSocket

Messages over a long-lived connection that starts as an HTTP request. The
transport a browser can hold open, and the usual way to reach a Comline
server from a web page.

## Facts

| | |
|---|---|
| Boundaries | messages: one frame per binary message, no prefix |
| Delivery | reliable, in order, never duplicated: it runs over TCP |
| Largest frame | whatever the WebSocket library or server allows, often less than 16 MiB |
| Either end sends | yes |
| End | a close message, or the underlying TCP connection ending |

## Framing and the frame limit

- **One frame per binary message.** WebSocket keeps message boundaries, so
  there's no `u32` prefix. Send frames as binary messages, not text.
- **Match the limits.** WebSocket libraries and proxies cap message size,
  often well below Comline's 16 MiB. Set the transport's `max_frame` to the
  smallest cap on the path, so an oversized call fails alone with
  `FrameTooLarge` rather than closing the connection at the other end.
- **A message over the limit doesn't put anything out of step**, unlike on a
  byte stream. Whether the connection survives is up to the WebSocket library.

## Comline's features

- **Everything works**, as on TCP: the handshake, every envelope, calls in both
  directions, which is how a server pushes to a browser, and every return form.
- **A dead peer can go unnoticed**, as on TCP. WebSocket's ping and pong
  messages notice one; browsers answer pings but can't send them.
- **Proxies close idle connections.** Something has to cross the connection
  now and then: pings from the server, or a call.

## Security

Use `wss://`, WebSocket over TLS. In a browser, the server should check the
`Origin` header, since any page can open a WebSocket to it.

## In each runtime

None ships. In TypeScript, a `Transport` around the browser's `WebSocket` (with
`binaryType = "arraybuffer"`) sends each frame as one message and queues
received messages for `recv`. Through the C ABI, open the connection with
`stream = 0`.
