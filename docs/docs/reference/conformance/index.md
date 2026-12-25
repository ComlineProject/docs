# Conformance

How Comline proves its implementations agree, and how it keeps track of
their speed, size and health over time. Each subject has its own page. This
one shows how they fit together.

## The pipeline

```mermaid
flowchart LR
    subgraph producers["Producers (each repository's CI)"]
        rt["runtime"]
        gen["generation"]
        rs["comline-rust"]
        ts["comline-typescript"]
        core["core"]
        cli["cli"]
        sim["simulator"]
    end
    producers -->|gates on pull requests| pr["pass / fail"]
    producers -->|reports on main| rb["reports branch"]
    gh["GitHub API"] --> col
    rb --> col["Observatory collector"] --> site["Observatory site"]
    rb --> docs["docs: Languages pages"]
```

1. **Pull requests are gated** in each repository's own CI: vectors and
   goldens must match, support claims must be proven, fuzz targets must
   survive a short run, and instruction counts must not grow more than 1%
   without a ledger entry.
2. **Pushes to the default branch publish reports**, one JSON file per
   measurement, conformance included, committed to the repository's `reports`
   branch.
3. **The Observatory collects** every report's history, so each published
   version can be opened and any two compared. It shows results and gates
   nothing.
4. **The docs render** the latest fuzz and bench results into the
   [Languages](../languages/index.md) pages at build time. The support tables
   there come from the reports committed on the default branches, and a weekly
   check catches any drift.

## Subjects

| Page | Proves or measures | Gate on pull requests | Published as |
| --- | --- | --- | --- |
| [Wire conformance](wire.md) | every runtime reproduces the wire contract byte for byte | yes: vectors current, claims proven | `<name>.claims.json` |
| [Generator conformance](generators.md) | each generator's output, and the features it claims | yes: goldens match, claims proven | `<lang>-codegen.claims.json` |
| [Fuzzing](fuzzing.md) | the reference's decoders are strict, canonical and panic-free; other runtimes match it on random inputs; the compiler's parsers never crash | yes: 60 s per target | `<name>.fuzz.json` |
| [Benchmarks](benchmarks.md) | instruction counts of shared and per-repository benchmarks | yes: 1% limit plus the ledger | `<name>.bench.json` |
| [Timings, size and coverage](timings.md) | compile time, CI time, artifact sizes, test coverage | no | `<name>.compile.json`, `.size.json`, `.coverage.json`; CI from the API |
| [Reports and the Observatory](reports.md) | how reports are published, collected and compared | — | — |

## Schedule

| When (UTC) | What |
| --- | --- |
| every pull request | conformance, short fuzz, bench gate |
| every push to a default branch | conformance, bench, size, coverage and compile reports published; long fuzz runs (runtime, core), published too |
| 03:17 nightly | long fuzz and property runs (runtime), differential tests against the reference (comline-typescript) |
| 03:47 nightly | long fuzz runs (core) |
| 04:30 daily, and every few hours if a report has changed | Observatory rebuilt |
| 06:00 daily | docs rebuilt, picking up the latest bench and fuzz reports |
| Mondays 07:45 | docs drift check of the Languages pages against conformance |
