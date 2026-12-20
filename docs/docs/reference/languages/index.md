# Languages

What Comline supports in each target language. Every language has its own
page, with what its **code generator** emits and what its **runtime** speaks
on the wire. The matrices below compare the languages side by side.

Nothing here is written by hand. Each entry comes from a conformance suite,
which checks the claim against what the generator actually does, so a
language page can't claim something that isn't true.

## What the states mean

| State | Generating a schema that uses the feature |
| --- | --- |
| ✅ **supported** | Works. |
| 🟡 **partial** | Works, with the limit the note states. |
| ⚪ **ignored** | Succeeds, but the output is what it would be without the feature: the types are right, the feature has no effect. `comline generation` warns, and so does the editor. |
| ❌ **unsupported** | Is refused, with an error naming every use. The editor warns at each use. |

A runtime's claims use the same words, about the wire:

| State | The runtime, for that wire feature |
| --- | --- |
| ✅ **supported** | Reproduces every example in the wire corpus, and decodes each back. |
| 🟡 **partial** | Does the same, except for the examples the note lists, which it's known to get wrong. |
| ❌ **unsupported** | Doesn't implement it. A peer must agree on something else at the handshake. |

## How a claim is proven

Each generator states its support in a `SUPPORT` table in its own crate. The
conformance suite in
[`ComlineProject/generation`](https://github.com/ComlineProject/generation)
runs every generator over a corpus of schemas and checks each claim against
what the generator actually does:

- **supported** or **partial**: a schema in the corpus uses the feature,
  generates, and matches its checked-in output. Where the feature can be taken
  out of the schema, the output must change without it; otherwise the feature
  is really being ignored.
- **ignored**: the output is identical with the feature taken out, apart from
  the IR hash, which names the schema.
- **unsupported**: every schema using the feature is refused, with an error
  naming the feature.

A claim that no schema in the corpus can back fails the suite. So a new
feature, or a generator that gains one, comes with a schema that proves it.
The proving schemas are named in each cell below.

Runtimes are proven against a shared wire corpus in
[`ComlineProject/runtime`](https://github.com/ComlineProject/runtime/tree/main/runtime/conformance):
for each wire feature, examples of exact bytes and the input that produces
them, plus bytes that must be refused. The Rust runtime is the reference that
the examples are taken from; every other runtime vendors them at a pinned
commit. A runtime's suite runs every example against it:

- **supported**: every example encodes to its bytes and decodes back, and
  every malformed one is refused. JSON compares as JSON, with numbers exact,
  so `1` and `1.0` are equal but a rounded large integer isn't.
- **partial**: as for supported, except for the listed examples, which must
  still fail. When one starts passing, the suite fails until the claim is
  upgraded.
- **unsupported**: the runtime reports every example as not implemented.

## Code generation, side by side

<!-- matrix:start -->
<!-- Rendered from each code generator's features.json by scripts/sync-language-support.py - don't edit by hand. -->

| Feature | [rust 1.85.0](rust.md) | [typescript 5.0](typescript.md) |
|---|---|---|
| structs <br><sub>`structs`</sub> | ✅ supported | ✅ supported |
| enums <br><sub>`enums`</sub> | ✅ supported | ✅ supported |
| optional fields <br><sub>`optional-fields`</sub> | ✅ supported | ✅ supported |
| arrays <br><sub>`arrays`</sub> | ✅ supported | ✅ supported |
| fixed-length arrays <br><sub>`fixed-arrays`</sub> | ✅ supported | 🟡 partial: rendered as `T[]`: the length isn't part of the type ([comline-typescript#184](https://github.com/ComlineProject/comline-typescript/issues/184)) |
| fixed arrays over 32 elements, nested <br><sub>`large-fixed-arrays-nested`</sub> | ❌ unsupported: a fixed array over 32 elements renders only as a struct or error field's own, non-optional type (serde's derive stops at 32) ([comline-rust#146](https://github.com/ComlineProject/comline-rust/issues/146)) | 🟡 partial: rendered as `T[]`: the length isn't part of the type ([comline-typescript#184](https://github.com/ComlineProject/comline-typescript/issues/184)) |
| unions <br><sub>`unions`</sub> | ❌ unsupported: Rust has no anonymous sum type to render one as ([comline-rust#51](https://github.com/ComlineProject/comline-rust/issues/51)) | ✅ supported |
| type aliases <br><sub>`type-aliases`</sub> | ✅ supported | ✅ supported |
| constants <br><sub>`constants`</sub> | ✅ supported | ✅ supported |
| protocols <br><sub>`protocols`</sub> | ✅ supported | ✅ supported |
| errors <br><sub>`errors`</sub> | ✅ supported | ✅ supported |
| functions that throw <br><sub>`throws`</sub> | ✅ supported | ✅ supported |
| validators <br><sub>`validators`</sub> | ✅ supported | ⚪ ignored: the types are generated; the checks aren't run yet ([core#96](https://github.com/ComlineProject/core/issues/96)) |
| imports between schemas <br><sub>`imports`</sub> | ✅ supported | ✅ supported |
| nested namespaces <br><sub>`nested-namespaces`</sub> | ✅ supported | ✅ supported |
| `lib` mode <br><sub>`lib-mode`</sub> | ✅ supported | ✅ supported |
| `external_std` <br><sub>`external-std`</sub> | ✅ supported | ✅ supported |
| linked dependencies <br><sub>`linked-dependencies`</sub> | ✅ supported | ❌ unsupported: a dependency is inlined: no npm package of its own to depend on yet ([generation#175](https://github.com/ComlineProject/generation/issues/175)) |
| `validate_on_decode` <br><sub>`validate-on-decode`</sub> | ✅ supported | ⚪ ignored: no checks are generated to run on decode yet ([core#96](https://github.com/ComlineProject/core/issues/96)) |
| JSON-RPC envelope <br><sub>`envelope-jsonrpc`</sub> | ✅ supported | ✅ supported |
| no handshake <br><sub>`handshake-none`</sub> | ✅ supported | ✅ supported |
| `comline.call@3` envelope <br><sub>`envelope-call3`</sub> | ✅ supported | ✅ supported |
| `comline.handshake@2` handshake <br><sub>`handshake-2`</sub> | ✅ supported | ✅ supported |
| connections <br><sub>`connections`</sub> | ✅ supported | ✅ supported |
| `async` <br><sub>`async`</sub> | ✅ supported | ⚪ ignored: handlers and senders always return Promises: the output is async either way |
| the `comline.packed@1` format <br><sub>`format-packed`</sub> | ✅ supported | ✅ supported |
| the `json@1` format <br><sub>`format-json`</sub> | ✅ supported | ✅ supported |
| the `msgpack@1` format <br><sub>`format-msgpack`</sub> | ✅ supported | ❌ unsupported: `@comline/runtime` has no MessagePack codec yet ([comline-typescript#182](https://github.com/ComlineProject/comline-typescript/issues/182)) |
| bounds <br><sub>`bounds`</sub> | ✅ supported | ✅ supported |
| single characters <br><sub>`chars`</sub> | ✅ supported | ✅ supported |

<!-- matrix:end -->

## Runtimes, side by side

<!-- runtime-matrix:start -->
<!-- Rendered from ComlineProject/runtime's conformance corpus and each runtime's report by scripts/sync-language-support.py - don't edit by hand. -->

| Feature | [rust](rust.md#runtime) | [typescript](typescript.md#runtime) |
|---|---|---|
| name hash <br><sub>`name-hash`</sub> | ✅ supported | ✅ supported |
| handshake <br><sub>`handshake-1`</sub> | ✅ supported | ✅ supported |
| outcome <br><sub>`outcome`</sub> | ✅ supported | ✅ supported |
| comline.call@1 envelope <br><sub>`envelope-call1`</sub> | ✅ supported | ✅ supported |
| comline.call@2 envelope <br><sub>`envelope-call2`</sub> | ✅ supported | ✅ supported |
| comline.call@3 envelope <br><sub>`envelope-call3`</sub> | ✅ supported | ✅ supported |
| comline.handshake@2 handshake <br><sub>`handshake-2`</sub> | ✅ supported | ❌ unsupported: Handshake2 runs on the Comline core (ABI 0.3), whose C and Node replays in the runtime repo prove these vectors; this harness doesn't drive the core's steps itself yet (specification#25) |
| stream framing <br><sub>`stream`</sub> | ✅ supported | ❌ unsupported: no length-prefixed framing or frame limit yet: the transports are message-oriented ([comline-typescript#80](https://github.com/ComlineProject/comline-typescript/issues/80)) |
| JSON-RPC envelope <br><sub>`envelope-jsonrpc`</sub> | ✅ supported | ✅ supported |
| JSON wire format <br><sub>`format-json`</sub> | ✅ supported | 🟡 partial: decoding doesn't check enum variants or integer ranges ([comline-typescript#57](https://github.com/ComlineProject/comline-typescript/issues/57)) |
| MessagePack wire format <br><sub>`format-msgpack`</sub> | ✅ supported | ❌ unsupported: JSON and comline.packed@1 ship ([comline-typescript#182](https://github.com/ComlineProject/comline-typescript/issues/182)) |
| packed wire format <br><sub>`format-packed`</sub> | ✅ supported | ✅ supported |
| packed sizes <br><sub>`sizes-packed`</sub> | ✅ supported | ❌ unsupported: no exact encoded size yet: the encoders don't report how many bytes a value takes ([comline-typescript#162](https://github.com/ComlineProject/comline-typescript/issues/162)) |
| MessagePack sizes <br><sub>`sizes-msgpack`</sub> | ✅ supported | ❌ unsupported: no exact encoded size yet, and msgpack@1 itself doesn't ship ([comline-typescript#162](https://github.com/ComlineProject/comline-typescript/issues/162)) |
| JSON sizes <br><sub>`sizes-json`</sub> | ✅ supported | ❌ unsupported: no exact encoded size or upper bound yet: the encoder doesn't report how many bytes a value takes ([comline-typescript#162](https://github.com/ComlineProject/comline-typescript/issues/162)) |

<!-- runtime-matrix:end -->

## Elsewhere

- [Observatory](https://comlineproject.github.io/observatory/) keeps every published version of these tables, as
  [runtime](https://comlineproject.github.io/observatory/conformance/wire/) and [code generation](https://comlineproject.github.io/observatory/conformance/codegen/)
  matrices you can open at any version or compare between two, alongside the
  runtime's benchmarks and fuzzing over time.
- `comline targets --features` prints the code generation support for the
  generators your `comline` was built with, and `--json` prints it as JSON (see
  the [CLI](../tools/cli/index.md)).
- In the editor, a schema using a feature that a language declared in
  `config.idp` can't generate gets a warning at the use. Hovering the language
  in `config.idp` shows what its generator supports.
- Each generator's repository README carries its own table:
  [comline-rust](https://github.com/ComlineProject/comline-rust#features),
  [comline-typescript](https://github.com/ComlineProject/comline-typescript#features).
