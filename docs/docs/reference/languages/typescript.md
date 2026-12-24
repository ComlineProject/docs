# TypeScript

What Comline supports in TypeScript, as its conformance suites prove it. For how
to use it, see the [TypeScript guide](../../languages/typescript/index.md). The states are explained in the
[overview](index.md#what-the-states-mean).

## Code generation

What the [`comline-typescript`](https://github.com/ComlineProject/comline-typescript) generator emits
for each language feature, and the conformance fixtures that prove it.

<!-- codegen:start -->
<!-- Rendered from each code generator's features.json by scripts/sync-language-support.py - don't edit by hand. -->

Generator `typescript#5.0`.

| Feature | What it covers | State | Proven by |
|---|---|---|---|
| structs <br><sub>`structs`</sub> | `struct` declarations | ✅ supported | `primitives`, `optional_and_arrays`, `type_refs`, `protocol`, `shapes`, `cross_schema`, `import_alias`, `import_glob`, `nested_namespace`, `external_std`, `validators`, `validators_on_decode`, `unions`, `large_fixed_arrays_nested`, `lockstep`, `format_json`, `bounds`, `chars`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `dependency_imports` |
| enums <br><sub>`enums`</sub> | `enum` declarations | ✅ supported | `enum_basic` |
| optional fields <br><sub>`optional-fields`</sub> | fields marked `optional` | ✅ supported | `optional_and_arrays`, `type_refs`, `shapes`, `cross_schema`, `validators`, `validators_on_decode`, `large_fixed_arrays_nested`, `bounds`, `dependency_imports` |
| arrays <br><sub>`arrays`</sub> | variable-length arrays, `T[]` | ✅ supported | `optional_and_arrays`, `type_refs`, `shapes`, `cross_schema`, `validators`, `validators_on_decode`, `large_fixed_arrays_nested`, `lockstep`, `bounds`, `dependency_imports` |
| fixed-length arrays <br><sub>`fixed-arrays`</sub> | fixed-length arrays, `T[N]` | 🟡 partial: rendered as `T[]`: the length isn't part of the type ([comline-typescript#184](https://github.com/ComlineProject/comline-typescript/issues/184)) | `shapes`, `large_fixed_arrays_nested` |
| fixed arrays over 32 elements, nested <br><sub>`large-fixed-arrays-nested`</sub> | a `T[N]` with N over 32 anywhere but a field's own, non-optional type: inside another array, optional, an alias, an argument or a return | 🟡 partial: rendered as `T[]`: the length isn't part of the type ([comline-typescript#184](https://github.com/ComlineProject/comline-typescript/issues/184)) | `large_fixed_arrays_nested` |
| unions <br><sub>`unions`</sub> | `union(A B ...)` types | ✅ supported | `unions` |
| type aliases <br><sub>`type-aliases`</sub> | `type Name = ...` declarations | ✅ supported | `validators`, `validators_on_decode`, `unions`, `bounds` |
| constants <br><sub>`constants`</sub> | `const` declarations | ✅ supported | `constant`, `shapes`, `validators`, `validators_on_decode` |
| protocols <br><sub>`protocols`</sub> | `protocol` declarations and their functions | ✅ supported | `protocol`, `error_shapes`, `validators`, `validators_on_decode`, `envelope_jsonrpc`, `handshake_none`, `envelope_call3`, `handshake_2`, `lockstep`, `connections`, `connections_async`, `connections_jsonrpc`, `connections_default`, `format_json`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| errors <br><sub>`errors`</sub> | `error` declarations | ✅ supported | `protocol`, `error_shapes`, `lockstep`, `format_json` |
| functions that throw <br><sub>`throws`</sub> | functions declared with `! Error` | ✅ supported | `protocol`, `error_shapes`, `lockstep`, `format_json` |
| validators <br><sub>`validators`</sub> | `@validators` on fields and type aliases, checked in generated code | ⚪ ignored: the types are generated; the checks aren't run yet ([core#96](https://github.com/ComlineProject/core/issues/96)) | `validators`, `validators_on_decode` |
| imports between schemas <br><sub>`imports`</sub> | `use` of another schema's declarations | ✅ supported | `cross_schema`, `import_alias`, `import_glob`, `nested_namespace`, `external_std`, `validators`, `validators_on_decode`, `dependency_protocol`, `dependency_and_own_protocols`, `dependency_imports` |
| nested namespaces <br><sub>`nested-namespaces`</sub> | schemas in subdirectories (`chat::admin`) | ✅ supported | `nested_namespace`, `external_std`, `validators`, `validators_on_decode`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset`, `dependency_imports` |
| `lib` mode <br><sub>`lib-mode`</sub> | `--mode lib`: a buildable package, not bare source files | ✅ supported | `nested_namespace`, `external_std` |
| `external_std` <br><sub>`external-std`</sub> | `[generate] external_std`: `std` referenced as its own package | ✅ supported | `external_std` |
| linked dependencies <br><sub>`linked-dependencies`</sub> | `[generate] dependencies = "link"`: each dependency referenced as its own package, not inlined | ❌ unsupported: a dependency is inlined: no npm package of its own to depend on yet ([generation#175](https://github.com/ComlineProject/generation/issues/175)) | `linked_dependency` |
| `validate_on_decode` <br><sub>`validate-on-decode`</sub> | `[generate] validate_on_decode`: decoding runs the checks | ⚪ ignored: no checks are generated to run on decode yet ([core#96](https://github.com/ComlineProject/core/issues/96)) | `validators_on_decode` |
| JSON-RPC envelope <br><sub>`envelope-jsonrpc`</sub> | `@envelope = "jsonrpc"` (or as the package default) | ✅ supported | `envelope_jsonrpc`, `connections_jsonrpc` |
| no handshake <br><sub>`handshake-none`</sub> | `@handshake = "none"` (or as the package default) | ✅ supported | `handshake_none` |
| `comline.call@3` envelope <br><sub>`envelope-call3`</sub> | `@envelope = "comline.call@3"` (or as the package default): calls addressed by wire numbers | ✅ supported | `envelope_call3`, `handshake_2`, `connections_default`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| `comline.handshake@2` handshake <br><sub>`handshake-2`</sub> | `@handshake = "comline.handshake@2"` (or as the package default): compatibility checked by each version's facts, calls the peer lacks failing locally | ✅ supported | `handshake_2`, `connections_default`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| connections <br><sub>`connections`</sub> | protocols on a connection, with calls in both directions: `comline.call@3` (the default) or `comline.call@2`, or `@provider = Client` / `Multiple` | ✅ supported | `protocol`, `error_shapes`, `validators`, `validators_on_decode`, `handshake_none`, `envelope_call3`, `handshake_2`, `connections`, `connections_async`, `connections_jsonrpc`, `connections_default`, `format_json`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| `async` <br><sub>`async`</sub> | `[generate] async`: connection protocols get async handlers and senders | ⚪ ignored: handlers and senders always return Promises: the output is async either way | `connections_async` |
| the `comline.packed@1` format <br><sub>`format-packed`</sub> | `wire.format = "comline.packed@1"`, the default: fixed-width fields, no tags | ✅ supported | `protocol`, `error_shapes`, `validators`, `validators_on_decode`, `handshake_none`, `envelope_call3`, `handshake_2`, `lockstep`, `connections`, `connections_async`, `connections_default`, `dependency_protocol`, `dependency_and_own_protocols`, `nested_protocol`, `connections_subset` |
| the `json@1` format <br><sub>`format-json`</sub> | `wire.format = "json@1"` | ✅ supported | `format_json` |
| the `msgpack@1` format <br><sub>`format-msgpack`</sub> | `wire.format = "msgpack@1"` | ❌ unsupported: `@comline/runtime` has no MessagePack codec yet ([comline-typescript#182](https://github.com/ComlineProject/comline-typescript/issues/182)) | `format_msgpack` |
| bounds <br><sub>`bounds`</sub> | a maximum or exact length on a string or list (`char[max 64]`, `char[8]`, `T[max N]`), or a depth limit (`@max_depth`): checked while decoding and encoding | ✅ supported | `bounds` |
| single characters <br><sub>`chars`</sub> | `char`: one Unicode scalar value | ✅ supported | `chars` |

<!-- codegen:end -->

## Runtime

What the [`@comline/runtime`](https://github.com/ComlineProject/comline-typescript/tree/main/runtime) runtime speaks on the wire, proven against the
shared [wire corpus](https://github.com/ComlineProject/runtime/tree/main/runtime/conformance):
byte-exact examples of the handshake, the outcomes, each envelope and each
wire format. The claims are in [`conformance-support.json`](https://github.com/ComlineProject/comline-typescript/blob/main/runtime/conformance-support.json).

<!-- runtime:start -->
<!-- Rendered from ComlineProject/runtime's conformance corpus and each runtime's report by scripts/sync-language-support.py - don't edit by hand. -->

Runtime `typescript`.

| Feature | What it covers | State | Proven by |
|---|---|---|---|
| name hash <br><sub>`name-hash`</sub> | FNV-1a 64 of a wire format or envelope name, as the handshake carries it | ✅ supported | [9 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/name-hash.json) |
| handshake <br><sub>`handshake-1`</sub> | the fixed 31-byte frame each side sends first: magic, version, IR hash, wire format, envelope, capabilities | ✅ supported | [14 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/handshake-1.json) |
| outcome <br><sub>`outcome`</sub> | a response's outcome: ok with a payload, an error ordinal with its body, or a provider fault | ✅ supported | [8 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/outcome.json) |
| comline.call@1 envelope <br><sub>`envelope-call1`</sub> | Comline's own binary envelope of requests and responses | ✅ supported | [12 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-call1.json) |
| comline.call@2 envelope <br><sub>`envelope-call2`</sub> | the comline.call envelope with a request/reply kind and a protocol number, for calls in both directions and several protocols on one connection | ✅ supported | [16 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-call2.json) |
| comline.call@3 envelope <br><sub>`envelope-call3`</sub> | the comline.call envelope that addresses a call by its protocol's and function's wire numbers, both varints (calls = by_id); replies as comline.call@2 | ✅ supported | [19 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-call3.json) |
| comline.handshake@2 handshake <br><sub>`handshake-2`</sub> | the compatibility-checking handshake: its hello, answer and verdict messages, and its negotiation steps under every parameter, with every refusal reason | ❌ unsupported: Handshake2 runs on the Comline core (ABI 0.3), whose C and Node replays in the runtime repo prove these vectors; this harness doesn't drive the core's steps itself yet (specification#25) | — |
| stream framing <br><sub>`stream`</sub> | frames on a byte stream (TCP, a pipe): each behind a u32 little-endian length prefix, refused over the limit, by default 16 MiB (16777216 bytes) in every runtime, or 32767 bytes where a size is 16 bits | ❌ unsupported: no length-prefixed framing or frame limit yet: the transports are message-oriented ([comline-typescript#80](https://github.com/ComlineProject/comline-typescript/issues/80)) | — |
| JSON-RPC envelope <br><sub>`envelope-jsonrpc`</sub> | JSON-RPC 2.0 requests and responses, a fault as -32603 | ✅ supported | [62 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/envelope-jsonrpc.json) |
| JSON wire format <br><sub>`format-json`</sub> | values as UTF-8 JSON: a struct as an object | 🟡 partial: decoding doesn't check enum variants or integer ranges ([comline-typescript#57](https://github.com/ComlineProject/comline-typescript/issues/57)) <br>fails: `format-json/decode-unknown-variant`, `format-json/decode-wider-integer-overflow` | [94 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/format-json.json) |
| MessagePack wire format <br><sub>`format-msgpack`</sub> | values as MessagePack: a struct as an array | ❌ unsupported: JSON and comline.packed@1 ship ([comline-typescript#182](https://github.com/ComlineProject/comline-typescript/issues/182)) | — |
| packed wire format <br><sub>`format-packed`</sub> | values as comline.packed@1: fixed-width fields back to back, varint lengths, no tags | ✅ supported | [110 cases](https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/format-packed.json) |
| packed sizes <br><sub>`sizes-packed`</sub> | how many bytes each kind of value takes in comline.packed@1, each rule proven by values written to exactly its minimum and maximum | ❌ unsupported: no exact encoded size yet: the encoders don't report how many bytes a value takes ([comline-typescript#162](https://github.com/ComlineProject/comline-typescript/issues/162)) | — |
| MessagePack sizes <br><sub>`sizes-msgpack`</sub> | how many bytes each kind of value takes in msgpack@1, each rule proven by values written to exactly its minimum and maximum | ❌ unsupported: no exact encoded size yet, and msgpack@1 itself doesn't ship ([comline-typescript#162](https://github.com/ComlineProject/comline-typescript/issues/162)) | — |
| JSON sizes <br><sub>`sizes-json`</sub> | how many bytes each kind of value takes in json@1, each rule proven by values written to exactly its minimum and maximum, or by a declared upper bound | ❌ unsupported: no exact encoded size or upper bound yet: the encoder doesn't report how many bytes a value takes ([comline-typescript#162](https://github.com/ComlineProject/comline-typescript/issues/162)) | — |

<!-- runtime:end -->

## Verification

The TypeScript runtime is also checked against the Rust reference on random
inputs, in addition to the vectors above. Its divergences from the reference are
tracked, each with the issue that will fix it.

### Differential properties

- [Property tests](https://github.com/ComlineProject/comline-typescript/tree/main/runtime/test/prop)
  (`fast-check`) run the same random types and values through this runtime and
  the `comline-reference` process, and compare what each encodes, accepts and
  refuses: the formats, the envelopes, the outcome and the handshake.
- Pull requests run a short suite; a nightly run takes 20,000 cases per
  property and opens an issue on a divergence outside the known classes.

The nightly run publishes its verdicts as `typescript.fuzz.json` on the
repository's [`reports`](https://github.com/ComlineProject/comline-typescript/tree/reports)
branch. The latest, fetched when this site was built:

--8<-- "_generated/reports/typescript.fuzz.md"

Every nightly run, charted: [Observatory → Fuzzing](https://comlineproject.github.io/observatory/fuzz/typescript-fuzz/).
Coverage-guided fuzzing (Jazzer.js) isn't set up yet.

### Divergences

<!-- divergences:start -->
<!-- Rendered from each runtime's verification reports by scripts/sync-language-support.py - don't edit by hand. -->

Where `typescript` and the reference are known to answer differently, from [`known-divergences.json`](https://github.com/ComlineProject/comline-typescript/blob/main/runtime/known-divergences.json). The differential tests report a difference in one of these classes and fail on any other.

| Class | What differs | Issue |
|---|---|---|
| `json-decode-unchecked-variants-and-ranges` | json@1 decoding accepts a string that isn't one of the enum's variants, and an integer outside its type's range; the reference refuses both | [comline-typescript#57](https://github.com/ComlineProject/comline-typescript/issues/57) |
| `json-decode-unchecked-shape` | json@1 decoding accepts the wrong JSON kind, a missing or repeated struct field, an integer spelled 1.0, 1e0 or -0, and a float past its range; the reference refuses them | [comline-typescript#73](https://github.com/ComlineProject/comline-typescript/issues/73) |
| `json-encode-f32-digits` | json@1 writes an f32 with the shortest digits of a double (1.401298464324817e-45), the reference with those of the f32 (1e-45): the same f32, not the same JSON number | [comline-typescript#74](https://github.com/ComlineProject/comline-typescript/issues/74) |
| `connection-replies-in-any-order` | Connection hands a reply to the call it answers in any order; an ordered (nested, blocking) Rust State refuses a reply that skips the innermost waiting call as an envelope error. TypeScript has only the async model | [comline-typescript#77](https://github.com/ComlineProject/comline-typescript/issues/77) |

<!-- divergences:end -->

### Benchmarks

Instruction counts for the
[shared workloads](../conformance/benchmarks.md#shared-definitions), under the
same ids as Rust's, each the median of up to five runs, in two tiers: with the
JIT's optimizing tier off (exact, so it tracks this runtime's own changes) and
on, after warm-up (closest to real use). Every push to `main` that changes
what's measured publishes `typescript.bench.json` on the
[`reports`](https://github.com/ComlineProject/comline-typescript/tree/reports)
branch. The latest, fetched when this site was built:

--8<-- "_generated/reports/typescript.bench.md"

Every published run, and the ratio to Rust per workload in both tiers:
[Observatory → Benchmarks](https://comlineproject.github.io/observatory/bench/typescript-bench/)
and [ratio to Rust](https://comlineproject.github.io/observatory/ratio/runtimes/).

### Conformance

comline-typescript's nightly workflow (03:17 UTC) installs `comline-reference`
at the runtime commit in `runtime/core/CORE_REV` and runs its property tests
(`runtime/test/prop/`) against it at many more runs than a pull request's.
Connection logic is compared through the `session` op. A failure opens or
comments on an issue. Coverage-guided fuzzing (Jazzer.js) isn't set up yet.
