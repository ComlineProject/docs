# Envelopes

How a call and its reply are framed on a connection: `comline.call@3`, the
default, which addresses a call by wire numbers, and `comline.call@2`, which
addresses it by position.

Before `comline.call@3` became the default, a package that took the defaults ran
on `comline.call@2`. Its first build after the change is a wire change, and its
next release a breaking one. Stating `wire = { envelope = "comline.call@2" }` keeps
the old wire. See [Defaults before `comline.handshake@2`](../handshakes/index.md#defaults-before-comlinehandshake2).

Both envelopes carry frames in either direction, so either end can start a
call, and several protocols can share one connection. Every frame starts
with a kind byte: `0` for a request, `1` for a reply.

**Varints** are unsigned LEB128, as in [`comline.packed@1`](../formats/comline.packed@1.md): 7 bits per
byte, low bits first, high bit set on every byte but the last. A protocol
or function number is a `u16`, so it takes 1 to 3 bytes. Only the shortest
form is accepted: `80 00` for 0 is refused, and so is a value above 65535.

## The outcome

A reply's outcome, the same in both envelopes:

| Outcome | Bytes |
|   ---   |  ---  |
| ok      | `00`, then the result |
| error   | `01`, the error's ordinal (`u16` LE), then its body |
| fault   | `02`  |

## Proven by

The byte-exact vectors in the runtime's corpus:
`envelope-call2` and `envelope-call3`
([vectors](https://github.com/ComlineProject/runtime/tree/main/runtime/conformance/vectors)).
These include rejections: an unknown kind, overlong or out-of-range
numbers, a short request, and a reply read as a request.

