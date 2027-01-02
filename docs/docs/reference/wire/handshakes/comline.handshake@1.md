# `comline.handshake@1`

Each end sends one fixed 31-byte frame and refuses unless the peer's
matches:

| Bytes | Field |
| --- | --- |
| 2 | magic, `"CO"` |
| 1 | version, `01` |
| 8 | the schema fingerprint (IR hash), `u64` LE |
| 8 | the format's name hash (FNV-1a 64), `u64` LE |
| 8 | the envelope's name hash, `u64` LE |
| 4 | capability bits, `u32` LE (advisory) |

Any edit to the schema changes the fingerprint, so the two ends must have
been built from the same schema.

## Facts

<!-- facts:start -->
<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->

| Fact | Says | Value |
| --- | --- | --- |
| `schema_agreement` | Whether the handshake checks both ends were built from compatible schemas. | `true`: it does, and refuses a peer that wasn't |
| `wire_agreement` | Whether the handshake checks both ends use the same format and envelope. | `true`: it does, and refuses a peer that doesn't |
| `schema_comparison` | What the handshake compares to judge two ends' schemas, which decides whether a change in one protocol can refuse the others: sets of protocols on their own connections need `per_protocol`. A profile that doesn't state it is `whole_schema`, the safe reading: such a handshake can't carry sets. | `whole_schema`: the whole package at once, by one fingerprint, so any change refuses every protocol |

<!-- facts:end -->
