# Fuzzing

How the reference runtime is fuzzed, how other runtimes are tested against it
on random inputs, and how the compiler is fuzzed. The source of truth is the
runtime's
[`runtime/fuzz/README.md`](https://github.com/ComlineProject/runtime/blob/main/runtime/fuzz/README.md)
and, for [the compiler](#the-compiler), core's
[`core/fuzz/README.md`](https://github.com/ComlineProject/core/blob/master/core/fuzz/README.md).

For context, when **"reference runtime"** is mentioned, it is talking about the [reference runtime repository](https://github.com/ComlineProject/runtime/tree/main/runtime/reference).

The Rust runtime is the reference every other runtime is checked against, so
its decoders must be strict, canonical and panic-free. Two kinds of test
check that:

- **Coverage-guided fuzzing** (`cargo-fuzz`, libFuzzer, nightly Rust) on raw
  bytes.
- **Property tests** (`proptest`) on structured inputs: round trips over
  random types and values, the C ABI against the runtime's core, and the sizes
  the compiler computes against what the encoders write.

## Flow

```mermaid
flowchart LR
    vec["conformance vectors"] -->|seed-corpus.sh| corpus["corpus/&lt;target&gt;/"]
    corpus --> fuzz["cargo fuzz run"]
    fuzz -->|finding| tmin["cargo fuzz tmin"]
    tmin --> fix["fix + found-* vector"]
    fix --> vec
    fuzz --> rep["rust.fuzz.json"]
    rep --> branch["reports branch"]
```

1. **Seed.** `seed-corpus.sh` writes every conformance vector's bytes, every
   test mirror's samples and whole connection exchanges into
   `corpus/<target>/`, encoded as each target reads its input. The fuzzer
   starts from real frames, not from nothing.
2. **Fuzz.** Each target reads its input through a fixed grammar, one byte
   per choice, so a seed can be written back in it. Memory is capped
   (`-rss_limit_mb=2048 -malloc_limit_mb=512`), and going past a cap counts as
   a crash.
3. **Report.** langsframew's `report-fuzz` action turns libFuzzer's stats and
   the property tests' verdicts into `rust.fuzz.json`.
4. **A finding becomes a vector.** Minimize it, fix the runtime (never weaken
   the assertion), add the input as a `found-*` case and propose it to the
   [specification](wire.md#flow). Every runtime that takes that version checks
   it on every run.

## Targets

| Target | Checks |
| --- | --- |
| `decode_no_panic` | decoding never panics, stays within the memory caps, and anything it accepts passes `check` |
| `packed_canonical` | bytes that decode in `comline.packed@1` re-encode to exactly themselves |
| `envelope_decode` | every envelope, outcome and handshake decoder: no panic; binary frames re-encode exactly; JSON-RPC decodes the same after a round trip |
| `seed_vs_derive` | the conformance crate's `TypeSeed` accepts, refuses and reads exactly what a `serde` derive does |
| `stream_split` | stream framing splits and prefixes exactly by the declared length and limit |
| `ffi_feed` | the C ABI keeps its own rules: no panic crosses, statuses and spans are valid, no allocation after `comline_connection_new` |
| `ffi_vs_core` | the C ABI gives the same results as the core called directly |
| `ffi_handshake2` | a `comline.handshake@2` connection through the C ABI, under any side and parameters, fed any frames |
| `sizes_vs_core` | the least and most bytes the compiler computes for a type: every value's encoding is within them, in every format, and the compiler's smallest and largest values reach them |

Property tests: `conformance/tests/properties.rs` (round trips over random
types and values), `ffi/tests/differential.rs` (the C ABI against the
core on random sequences) and `fuzz/tests/sizes.rs` (what `sizes_vs_core`
checks, on random types, and the sizes too large for a vector).

## When it runs

| Run | Fuzzing | Property tests | On failure |
| --- | --- | --- | --- |
| Every pull request | 60 s per target, seeded corpus | default case count, with `cargo test` | the check fails |
| Every push to `main`, nightly (03:17 UTC) and manual | 600 s per target on every core of the runner, corpus cached between runs | `PROPTEST_CASES=100000` (20000 for the sizes) | the minimized crash is uploaded, and an issue titled after the target is opened (unless one is open). Nobody's pull request is blocked |

## Other runtimes

A runtime that isn't the reference compares itself with it through
`comline-reference`, which answers any [ops protocol](wire.md#the-ops-protocol)
question.

## The compiler

core fuzzes what reads user input, its guarantee checks and its IR migrations,
with targets of its own:

| Target | Checks |
| --- | --- |
| `ids_parse` | the schema parser never panics, overflows the stack or runs out of memory, and refuses with a diagnostic that points inside the input |
| `ids_compile` | the same for the schema compiler, on what parses |
| `idp_parse` | the same for the `config.idp` parser, then its interpreter on what parses |
| `unverified_oracle` | a package builds exactly when an oracle that knows only the rules says every guarantee given up was acknowledged and accepted |
| `store_migrate` | the IR migration engine: it never panics on arbitrary bytes, what it migrates verifies, and a value of the format encodes and decodes back to itself |

A pull request that touches the compiler runs each target for 60 seconds. A
push to `master` that touches it, and the nightly run (03:47 UTC), give each ten
minutes, and open an issue on a failure.

## Outputs

| Report | Written by | Published |
| --- | --- | --- |
| `rust.fuzz.json` | runtime `fuzz.yml`, every run | every push to `main`, or a manual run there |
| `core.fuzz.json` | core `fuzz.yml`, every run | every push to `master` that touches the compiler, or a manual run there |
| `typescript.fuzz.json` | comline-typescript `nightly.yml`, pass or fail | every nightly run |

Each goes to its repository's `reports` branch. The
[Observatory](reports.md) charts executions, corpus size, findings and
property verdicts per target, and the [Rust](../languages/rust.md) and
[TypeScript](../languages/typescript.md) pages render their latest report. The
format is in the
[fuzz README](https://github.com/ComlineProject/runtime/blob/main/runtime/fuzz/README.md#the-report).

Pull requests write the report as an artifact only.
