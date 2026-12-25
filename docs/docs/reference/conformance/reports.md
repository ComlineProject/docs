# Reports and the Observatory

How every result on the other pages reaches the
[Observatory](https://comlineproject.github.io/observatory/), where each
published version can be opened and any two compared. The source of truth is
the Observatory's
[`README.md`](https://github.com/ComlineProject/observatory/blob/main/README.md)
and the
[data contract](https://kinflou.github.io/langsframew/reference/DATA.html) of
[langsframew](https://github.com/Kinflou/langsframew), which collects the
reports and builds the site.

The Observatory only shows results. Every gate stays in the producing
repository's own CI.

## Flow

```mermaid
flowchart LR
    ci["producers' CI"] -->|publish-report| rb["reports branch<br/>&lt;name&gt;.&lt;kind&gt;.json"]
    lists["specification<br/>features.json<br/>codegen.json"] --> col
    api["GitHub API<br/>workflow runs"] --> col
    rb --> col["collector<br/>sources.yaml"]
    col --> data["static dataset"] --> site["site"]
```

1. **Producers publish.** A repository's CI writes a JSON report, and
   langsframew's `publish-report` action commits it to the repository's
   `reports` branch.
2. **Each commit is one version.** The collector walks every source's branch
   first-parent, and each commit that changed the report becomes a version.
   `git log -- <report>` on the `reports` branch is the series. Conformance
   is counted by the commit it measured instead: when a commit's targets
   publish one after the other, that's still one version.
3. **Versions are labelled by release.** A version is `<cycle>-dev.<n>`,
   where the cycle is the oldest release tag containing the measured commit,
   or `unreleased`. Labels are recomputed on every run, so a new tag regroups
   older versions.
4. **The site renders the dataset.** It's a static SvelteKit site, rebuilt
   daily at 04:30 UTC, on every push to the observatory and on demand. In
   between, a scheduled check every few hours rebuilds it if a report has
   changed.

## Publishing

`Kinflou/langsframew/.github/actions/publish-report`, which callers pin to a
commit:

- is called only from the default branch, a schedule or a manual run, never
  from a pull request. Anywhere else, callers pass `dry-run: true`;
- needs `permissions: contents: write` and a checkout with `fetch-depth: 0`;
- requires each report to carry the `commit` it measured, and skips a report
  older than the one already published, so a slow run never overwrites a
  newer one;
- can publish a `readme` as the branch's `README.md`, which says what the
  branch holds (`.github/reports-branch.md` in each repository);
- can `merge` a conformance report measured on one target only into the
  published one. The other targets' results stay, each with the commit it
  measured.

Conformance results are published this way too, as `<name>.claims.json`. The
collector judges each claim against the specification's lists of features:
[`features.json`](https://github.com/ComlineProject/specification/blob/main/features.json)
for the wire and
[`codegen.json`](https://github.com/ComlineProject/specification/blob/main/codegen.json)
for the generators. The same proofs also write the reports committed on the
default branches. The [Languages](../languages/index.md) pages are rendered
from those, and the Observatory doesn't read them.

## Sources

[`sources.yaml`](https://github.com/ComlineProject/observatory/blob/main/sources.yaml)
lists everything the collector reads. A source that fails (unreachable, no
versions, a report that doesn't parse) is shown as unpublished with a reason,
and the rest still build.

| Kind | Page | Sources |
| --- | --- | --- |
| `conformance` | [Wire](wire.md), [Generators](generators.md) | `wire` matrix: the Rust runtime, its C ABI and the TypeScript runtime; `codegen` matrix: comline-rust and comline-typescript |
| `fuzz` | [Fuzzing](fuzzing.md) | runtime, core, comline-typescript |
| `bench` | [Benchmarks](benchmarks.md) | runtime, core, comline-typescript |
| `compile` | [Timings](timings.md#compile-time) | runtime, core, cli |
| `ci` | [Timings](timings.md#ci-time) | runtime, core, cli, generation, comline-rust, comline-typescript, language-server, simulator, docs, observatory, from the GitHub API |
| `size` | [Timings](timings.md#size) | runtime, cli, simulator, comline-typescript |
| `coverage` | [Timings](timings.md#coverage) | runtime, core, cli, generation, comline-typescript |

A conformance matrix combines its sources into one table. Their histories are
separate, so a matrix version is a point in time: each source at its newest
version on or before that date.

## Reading the site

- Every kind has an index page and a page per source. Each
  [component](https://comlineproject.github.io/observatory/component/), a
  library or a binary, has a page with everything measured about it.
- **[Benchmark ratios](https://comlineproject.github.io/observatory/ratio/)**
  put benchmarks of the same work side by side, as multiples of a reference.
  Each comparison has its own page: the runtimes, the call envelopes, the
  formats, what an observer costs, and what the C ABI adds to a direct call.
  A click on a ratio shows the instruction count behind it.
- **Compare:** pick two versions, and the URL keeps them (`?a=<label>&b=<label>`;
  for a matrix, `?a=<source>:<label>`). A table shows the change per metric,
  coloured by whether higher or lower is better for it.
- **Steps:** a step is a benchmark's move, between two consecutive versions,
  beyond the limit in its repository's regression ledger: 1% of the
  instruction count in both runtime and core. A rise is marked accepted when a
  ledger entry explains it, and unexplained otherwise. A drop is an
  improvement. See [Benchmarks](benchmarks.md#the-gate).

## Running locally

From a langsframew checkout next to the observatory's:

```sh
cargo run --release -- collect --sources ../observatory/sources.yaml --out site/static/data \
    --local runtime=../runtime --local specification=../specification
cd site && npm ci && npm run dev
```

`--local name=path` reads an existing checkout's `origin/<branch>` refs
without writing to it, and the other repositories are cloned into a cache.
`--no-network` skips the GitHub API, which leaves the `ci` sources
unpublished.
