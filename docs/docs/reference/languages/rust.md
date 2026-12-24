# Rust

What Comline supports in Rust, as its conformance suites prove it. For how
to use it, see the [Rust guide](../../languages/rust/index.md). The states are explained in the
[overview](index.md#what-the-states-mean).

## Code generation

What the [`comline-rust`](https://github.com/ComlineProject/comline-rust) generator emits
for each language feature, and the conformance fixtures that prove it.

<!-- codegen:start -->
<!-- Rendered from each code generator's features.json by scripts/sync-language-support.py - don't edit by hand. -->

Generator `rust#1.85.0`.

| Feature | What it covers | State | Proven by |
|---|---|---|---|
| structs <br><sub>`structs`</sub> | `struct` declarations | ✅ supported | `primitives`, `optional_and_arrays`, `type_refs`, `protocol`, `shapes`, `cross_schema`, `import_alias`, `import_glob`, `nested_namespace`, `external_std`, `validators`, `validators_on_decode`, `lockstep`, `format_json`, `format_msgpack`, `bounds`, `chars`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `dependency_imports`, `linked_dependency` |
| enums <br><sub>`enums`</sub> | `enum` declarations | ✅ supported | `enum_basic` |
| optional fields <br><sub>`optional-fields`</sub> | fields marked `optional` | ✅ supported | `optional_and_arrays`, `type_refs`, `shapes`, `cross_schema`, `validators`, `validators_on_decode`, `bounds`, `dependency_imports`, `linked_dependency` |
| arrays <br><sub>`arrays`</sub> | variable-length arrays, `T[]` | ✅ supported | `optional_and_arrays`, `type_refs`, `shapes`, `cross_schema`, `validators`, `validators_on_decode`, `lockstep`, `bounds`, `dependency_imports`, `linked_dependency` |
| fixed-length arrays <br><sub>`fixed-arrays`</sub> | fixed-length arrays, `T[N]` | ✅ supported | `shapes` |
| fixed arrays over 32 elements, nested <br><sub>`large-fixed-arrays-nested`</sub> | a `T[N]` with N over 32 anywhere but a field's own, non-optional type: inside another array, optional, an alias, an argument or a return | ❌ unsupported: a fixed array over 32 elements renders only as a struct or error field's own, non-optional type (serde's derive stops at 32) ([comline-rust#146](https://github.com/ComlineProject/comline-rust/issues/146)) | `large_fixed_arrays_nested` |
| unions <br><sub>`unions`</sub> | `union(A B ...)` types | ❌ unsupported: Rust has no anonymous sum type to render one as ([comline-rust#51](https://github.com/ComlineProject/comline-rust/issues/51)) | `unions` |
| type aliases <br><sub>`type-aliases`</sub> | `type Name = ...` declarations | ✅ supported | `validators`, `validators_on_decode`, `bounds` |
| constants <br><sub>`constants`</sub> | `const` declarations | ✅ supported | `constant`, `shapes`, `validators`, `validators_on_decode` |
| protocols <br><sub>`protocols`</sub> | `protocol` declarations and their functions | ✅ supported | `protocol`, `error_shapes`, `validators`, `validators_on_decode`, `envelope_jsonrpc`, `handshake_none`, `envelope_call3`, `handshake_2`, `lockstep`, `connections`, `connections_async`, `connections_jsonrpc`, `connections_default`, `format_json`, `format_msgpack`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| errors <br><sub>`errors`</sub> | `error` declarations | ✅ supported | `protocol`, `error_shapes`, `lockstep`, `format_json`, `format_msgpack` |
| functions that throw <br><sub>`throws`</sub> | functions declared with `! Error` | ✅ supported | `protocol`, `error_shapes`, `lockstep`, `format_json`, `format_msgpack` |
| validators <br><sub>`validators`</sub> | `@validators` on fields and type aliases, checked in generated code | ✅ supported | `validators`, `validators_on_decode` |
| imports between schemas <br><sub>`imports`</sub> | `use` of another schema's declarations | ✅ supported | `cross_schema`, `import_alias`, `import_glob`, `nested_namespace`, `external_std`, `validators`, `validators_on_decode`, `dependency_protocol`, `dependency_and_own_protocols`, `dependency_imports`, `linked_dependency` |
| nested namespaces <br><sub>`nested-namespaces`</sub> | schemas in subdirectories (`chat::admin`) | ✅ supported | `nested_namespace`, `external_std`, `validators`, `validators_on_decode`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset`, `dependency_imports`, `linked_dependency` |
| `lib` mode <br><sub>`lib-mode`</sub> | `--mode lib`: a buildable package, not bare source files | ✅ supported | `nested_namespace`, `external_std`, `linked_dependency` |
| `external_std` <br><sub>`external-std`</sub> | `[generate] external_std`: `std` referenced as its own package | ✅ supported | `external_std` |
| linked dependencies <br><sub>`linked-dependencies`</sub> | `[generate] dependencies = "link"`: each dependency referenced as its own package, not inlined | ✅ supported | `linked_dependency` |
| `validate_on_decode` <br><sub>`validate-on-decode`</sub> | `[generate] validate_on_decode`: decoding runs the checks | ✅ supported | `validators_on_decode` |
| JSON-RPC envelope <br><sub>`envelope-jsonrpc`</sub> | `@envelope = "jsonrpc"` (or as the package default) | ✅ supported | `envelope_jsonrpc`, `connections_jsonrpc` |
| no handshake <br><sub>`handshake-none`</sub> | `@handshake = "none"` (or as the package default) | ✅ supported | `handshake_none` |
| `comline.call@3` envelope <br><sub>`envelope-call3`</sub> | `@envelope = "comline.call@3"` (or as the package default): calls addressed by wire numbers | ✅ supported | `envelope_call3`, `handshake_2`, `connections_default`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| `comline.handshake@2` handshake <br><sub>`handshake-2`</sub> | `@handshake = "comline.handshake@2"` (or as the package default): compatibility checked by each version's facts, calls the peer lacks failing locally | ✅ supported | `handshake_2`, `connections_default`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| connections <br><sub>`connections`</sub> | protocols on a connection, with calls in both directions: `comline.call@3` (the default) or `comline.call@2`, or `@provider = Client` / `Multiple` | ✅ supported | `protocol`, `error_shapes`, `validators`, `validators_on_decode`, `handshake_none`, `envelope_call3`, `handshake_2`, `connections`, `connections_async`, `connections_jsonrpc`, `connections_default`, `format_json`, `format_msgpack`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| `async` <br><sub>`async`</sub> | `[generate] async`: connection protocols get async handlers and senders | ✅ supported | `connections_async` |
| the `comline.packed@1` format <br><sub>`format-packed`</sub> | `wire.format = "comline.packed@1"`, the default: fixed-width fields, no tags | ✅ supported | `protocol`, `error_shapes`, `validators`, `validators_on_decode`, `handshake_none`, `envelope_call3`, `handshake_2`, `lockstep`, `connections`, `connections_async`, `connections_default`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| the `json@1` format <br><sub>`format-json`</sub> | `wire.format = "json@1"` | ✅ supported | `format_json` |
| the `msgpack@1` format <br><sub>`format-msgpack`</sub> | `wire.format = "msgpack@1"` | ✅ supported | `format_msgpack` |
| bounds <br><sub>`bounds`</sub> | a maximum or exact length on a string or list (`char[max 64]`, `char[8]`, `T[max N]`), or a depth limit (`@max_depth`): checked while decoding and encoding | ✅ supported | `bounds` |
| single characters <br><sub>`chars`</sub> | `char`: one Unicode scalar value | ✅ supported | `chars` |

<!-- codegen:end -->

## Runtime

What the [`comline-runtime`](https://github.com/ComlineProject/runtime) runtime speaks on the wire, proven against the
shared [wire corpus](https://github.com/ComlineProject/specification):
byte-exact examples of the handshake, the outcomes, each envelope and each
wire format. The claims are in [`rust.json`](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/support/rust.json).

<!-- runtime:start -->
<!-- Rendered from ComlineProject/runtime's conformance corpus and each runtime's report by scripts/sync-language-support.py - don't edit by hand. -->

Runtime `rust`.

| Feature | What it covers | State | Proven by |
|---|---|---|---|
| name hash <br><sub>`name-hash`</sub> | FNV-1a 64 of a wire format or envelope name, as the handshake carries it | ✅ supported | [9 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/name-hash.json) |
| handshake <br><sub>`handshake-1`</sub> | the fixed 31-byte frame each side sends first: magic, version, IR hash, wire format, envelope, capabilities | ✅ supported | [14 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/handshake-1.json) |
| outcome <br><sub>`outcome`</sub> | a response's outcome: ok with a payload, an error ordinal with its body, or a provider fault | ✅ supported | [8 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/outcome.json) |
| comline.call@1 envelope <br><sub>`envelope-call1`</sub> | Comline's own binary envelope of requests and responses | ✅ supported | [12 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-call1.json) |
| comline.call@2 envelope <br><sub>`envelope-call2`</sub> | the comline.call envelope with a request/reply kind and a protocol number, for calls in both directions and several protocols on one connection | ✅ supported | [16 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-call2.json) |
| comline.call@3 envelope <br><sub>`envelope-call3`</sub> | the comline.call envelope that addresses a call by its protocol's and function's wire numbers, both varints (calls = by_id); replies as comline.call@2 | ✅ supported | [19 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-call3.json) |
| comline.handshake@2 handshake <br><sub>`handshake-2`</sub> | the compatibility-checking handshake: its hello, answer and verdict messages, and its negotiation steps under every parameter, with every refusal reason | ✅ supported | [76 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/handshake-2.json) |
| stream framing <br><sub>`stream`</sub> | frames on a byte stream (TCP, a pipe): each behind a u32 little-endian length prefix, refused over the limit, by default 16 MiB (16777216 bytes) in every runtime, or 32767 bytes where a size is 16 bits | ✅ supported | [24 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/stream.json) |
| JSON-RPC envelope <br><sub>`envelope-jsonrpc`</sub> | JSON-RPC 2.0 requests and responses, a fault as -32603 | ✅ supported | [62 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-jsonrpc.json) |
| JSON wire format <br><sub>`format-json`</sub> | values as UTF-8 JSON: a struct as an object | ✅ supported | [96 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/format-json.json) |
| MessagePack wire format <br><sub>`format-msgpack`</sub> | values as MessagePack: a struct as an array | ✅ supported | [98 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/format-msgpack.json) |
| packed wire format <br><sub>`format-packed`</sub> | values as comline.packed@1: fixed-width fields back to back, varint lengths, no tags | ✅ supported | [110 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/format-packed.json) |
| packed sizes <br><sub>`sizes-packed`</sub> | how many bytes each kind of value takes in comline.packed@1, each rule proven by values written to exactly its minimum and maximum | ✅ supported | [59 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/sizes-packed.json) |
| MessagePack sizes <br><sub>`sizes-msgpack`</sub> | how many bytes each kind of value takes in msgpack@1, each rule proven by values written to exactly its minimum and maximum | ✅ supported | [60 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/sizes-msgpack.json) |
| JSON sizes <br><sub>`sizes-json`</sub> | how many bytes each kind of value takes in json@1, each rule proven by values written to exactly its minimum and maximum, or by a declared upper bound | ✅ supported | [57 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/sizes-json.json) |

<!-- runtime:end -->

## Verification

The vectors above only cover cases someone wrote down. The Rust runtime is also
checked on inputs nobody wrote, and it is the **reference** the other runtimes
are compared against (see [Verification](../../proposals/shared-runtime-core/verification.md)).

### Fuzzing and properties

- Nine [`cargo-fuzz`](https://github.com/ComlineProject/runtime/tree/main/runtime/fuzz)
  targets: `decode_no_panic`, `packed_canonical`, `envelope_decode`,
  `seed_vs_derive`, `stream_split` and `sizes_vs_core`, and, for the
  [C ABI](c-abi.md), `ffi_feed`, `ffi_vs_core` and `ffi_handshake2`. What each
  checks is under [Fuzzing](../conformance/fuzzing.md#targets).
- [Property tests](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/tests/properties.rs)
  (`proptest`) over random types and values, run with `cargo test`.
- CI runs each target for a minute on every pull request. On every push to
  `main` and nightly it runs each for ten minutes, with the property tests at
  100,000 cases, and a failure there opens an issue. Each finding becomes a
  `found-*` vector, so every runtime checks it.

Every push to `main` publishes its results as `rust.fuzz.json` on the runtime's
[`reports`](https://github.com/ComlineProject/runtime/tree/reports) branch
(format: [the fuzz README](https://github.com/ComlineProject/runtime/blob/main/runtime/fuzz/README.md#the-report)).
The latest, fetched when this site was built:

--8<-- "_generated/reports/rust.fuzz.md"

Every published run since the first, charted and comparable between any two
runs: [Observatory → Fuzzing](https://comlineproject.github.io/observatory/fuzz/runtime-fuzz/).

### Divergences

<!-- divergences:start -->
<!-- Rendered from each runtime's verification reports by scripts/sync-language-support.py - don't edit by hand. -->

The Rust runtime is the reference the others are compared against, so it has no divergence classes of its own: a difference is the other runtime's to explain.

<!-- divergences:end -->

### Benchmarks

Instruction counts for the formats, envelopes, handshake and a connection step,
gated on every pull request against its base. Every push to `main` benches the
new head and publishes `rust.bench.json` on the runtime's
[`reports`](https://github.com/ComlineProject/runtime/tree/reports) branch.
The latest, fetched when this site was built:

--8<-- "_generated/reports/rust.bench.md"

Every published run, charted per benchmark and comparable between any
versions: [Observatory → Benchmarks](https://comlineproject.github.io/observatory/bench/runtime-bench/).
