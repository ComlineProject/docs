# Language Implementation

## Who maintains a language

!!! note "Context"
    A language in this context means maintenance of a language compatibility for Comline, which involves: runtime, generator, conformance, facts, fuzzing, benchmarks.

There is no named maintainer per language today — the project is set up so
that doesn't become a single point of failure as more languages (and more
people) show up. Each language's generator and runtime live together in
that language's own repo under the `ComlineProject` GitHub org, which holds
the published-package namespace (the npm scope, the future crates.io name,
and so on for later languages). A contributor gets *publish rights*, not
ownership of the name — releases run through CI trusted publishing (OIDC),
not a personal token, so one maintainer stepping away never orphans a
published package.

The full reasoning is in [Runtime & generation repo
structure](../../design/runtime-repo-structure.md#ownership-packaging) if
you want the detail; this page just needed to say it exists.

## How a language is maintained

A language is kept honest by checks, not by a person watching it. Its
repository runs the same kinds of check every other language does, and each
one either blocks a pull request or publishes a result anyone can look at.

| Part | Checked by | Blocks a pull request? |
| --- | --- | --- |
| Generator | [Generator conformance](../../reference/conformance/generators.md): its output matches its goldens, and every feature it claims is proven | yes |
| Runtime | [Wire conformance](../../reference/conformance/wire.md): it reproduces the wire contract byte for byte | yes |
| Fuzzing | [Fuzzing](../../reference/conformance/fuzzing.md): a short run on every pull request, a long one nightly | yes, the short run |
| Benchmarks | [Benchmarks](../../reference/conformance/benchmarks.md): instruction counts may not grow more than 1% without a ledger entry | yes |
| Timings, size, coverage | [Timings, size and coverage](../../reference/conformance/timings.md) | no, published only |

What a language supports is never written by hand. The generator's
`features.json` and the runtime's reports feed the
[Languages](../../languages/index.md) pages and the
[Observatory](../../reference/conformance/reports.md), and a weekly drift check
fails when the pages and the reports disagree.

Day to day, maintaining a language means:

- **Keeping up with the shared pieces.** A language pins `comline-core` and
  the generation repository by revision. A change there reaches it as drift in
  its own suite, and its pull request bumping the pin carries the new goldens.
- **Changing output on purpose.** A change to what the generator emits shows
  up as a diff in its goldens and is re-blessed deliberately, in that pull
  request.
- **Adding a feature with its proof.** A new claim in the support table needs a
  fixture that backs it, or the suite fails.

See [Conformance](../../reference/conformance/index.md) for how the checks fit
together and when each runs, and [Branch rules](../branch-rules.md) for what a
change needs before it merges.
