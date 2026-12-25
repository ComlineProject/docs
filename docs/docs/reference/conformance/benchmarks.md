# Benchmarks

How performance is measured, gated and published. The source of truth for
the shared definitions is the specification's
[`benches/README.md`](https://github.com/ComlineProject/specification/blob/main/benches/README.md).

The gates count **instructions** (Callgrind, under Valgrind, through
[Gungraun](https://github.com/gungraun/gungraun)), not time. Instruction
counts are deterministic, so a 1% limit holds on shared CI machines without
flaking. A gate compares a count only with the same benchmark's on another
commit, never across languages or machines. The Observatory's
[benchmark ratios](https://comlineproject.github.io/observatory/ratio/) do set
languages side by side: read those for orders of magnitude and trends, not for
single percentages.

## Flow

```mermaid
flowchart LR
    defs["shared definitions<br/>benches/*.json"] -->|vendored| rust["Rust benches"]
    defs -->|vendored| ts["TypeScript benches"]
    rust -->|pull request| gate["base vs head<br/>the ledger's limits"]
    rust -->|push to main| rep["&lt;lang&gt;.bench.json"]
    ts -->|push to main| rep
    core["core parser benches"] --> gate
    core --> rep
    rep --> branch["reports branch"] --> obs["Observatory"]
```

## Shared definitions

The specification's `benches/*.json` defines the work every runtime measures,
so ids line up across languages. Each file says what is inside the measured
region; anything it doesn't name (building inputs, allocating the output
buffer, I/O) is outside.

| File | Measures | Ids |
| --- | --- | --- |
| `formats.json` | encode and decode per format, per shape (`small-scalar`, `string-heavy`, `nested`, `large-array`, `enum-heavy`) | `format/<encode\|decode>/<shape>/<format>` |
| `envelopes.json` | envelope encode and decode per envelope, per payload size | `envelope/<encode\|decode>/<envelope>/<size>` |
| `handshake.json` | the handshake frame: encode, decode, check | `handshake/<encode\|decode\|check>` |
| `handshake2.json` | the `comline.handshake@2` hello: encode, decode, answer | `handshake2/<encode\|decode\|answer>` |
| `connection.json` | one connection step: issue a call, receive its reply | `connection/step` |

The files use the [conformance vectors'](wire.md) value encoding, plus a
`generate` rule for large values. `specs/bench.cue` specifies them, and the
runtime's `runtime/conformance/tests/bench_definitions.rs` checks them against
the Rust mirrors. The Rust benches are the reference: where the README and
they disagree, one of them has a bug.

## Per repository

| Repository | What | Metric | Pull request | Push to default branch |
| --- | --- | --- | --- | --- |
| runtime | the shared definitions (`runtime/core/benches`) and the C ABI (`runtime/ffi/bench`) | instructions | base and head in one job, **gated** | head benched, `rust.bench.json` published |
| core | the parser (`core/benches`, over `core/benches/inputs/`) | instructions (gated); wall time with Criterion (reported only) | base and head, **gated** | `core.bench.json` published |
| comline-typescript | the shared definitions, vendored | instructions in two tiers: `--no-opt` and optimizing after warm-up | each benchmark runs once, uncounted | counted, `typescript.bench.json` published |

- The runtime's C ABI benches add `ffi/abi/<call>` and `ffi/core/<call>`
  pairs. The job summary shows the crossing cost between them, for
  information only.
- comline-typescript isn't gated yet. The Observatory sets both of its tiers
  against Rust, under
  [Runtimes](https://comlineproject.github.io/observatory/ratio/runtimes/).
- Wall time is never gated: on shared runners it's noise.

## The gate

On a pull request, runtime and core bench the base and then the head in the
same job, on the same machine, with
[langsframew's bench actions](https://kinflou.github.io/langsframew/setting-up/benchmarks.html):

- A benchmark that grows by **more than its limit** fails. The limits are the
  ones in the base's ledger, `accepted-regressions.yaml`: a pull request that
  changes a limit is still judged by the old one.
- A benchmark the base had and the head doesn't run fails.
- A new benchmark has nothing to compare against, and is recorded only.

A cost that is the price of a fix is accepted in the diff, by appending to
the ledger's `accepted`:

```yaml
limits:
  instructions: 1              # in %

accepted:
  - pr: 123                    # the pull request that pays it
    bench: "handshake/check"   # one benchmark id, exactly
    metric: "instructions"     # the metric that grew
    max_percent: 2.37          # the most it may grow, in %
    reason: "check the peer's ids in constant time (#120)"
```

- An entry counts only in the pull request that adds it (`pr` must be its
  number), covers one benchmark's metric up to `max_percent`, and must be
  used.
- A `removed` entry (with an optional `renamed_to`) covers a dropped or
  renamed benchmark. A renamed one is compared under its new id.
- The ledger is append-only. Nothing is accepted by a label, a setting or a
  default.
- The job summary prints the entry to paste, with the measured growth rounded
  up.

The Observatory reads the ledger too: a rise beyond the limit between two
published versions is marked **accepted** when a ledger entry explains it, and
**unexplained** otherwise.

## Outputs

Reports go to each repository's `reports` branch, one commit per publish:
`rust.bench.json`, `core.bench.json`, `typescript.bench.json`. A pull
request's counts are in its job summary only.

```json
{
  "format": 2,
  "commit": "<the measured commit>",
  "toolchain": "rustc 1.99.1 (58cf8f9c3 2026-10-13)",
  "benches": {
    "format/encode/small-scalar/comline.packed@1": { "instructions": { "value": 123 } }
  }
}
```

A benchmark can have several metrics, each
`{"value", "runner"?, "spread"?}`. A metric with a `runner` is charted per
runner. What the runtime published before it moved to Gungraun is in format 1,
with one count per benchmark: `{"ir": 123}`. See langsframew's
[data contract](https://kinflou.github.io/langsframew/reference/DATA.html#bench).

The core parser also has local-only Criterion runs (`core/benches/run_bench.sh`)
that write HTML reports.
