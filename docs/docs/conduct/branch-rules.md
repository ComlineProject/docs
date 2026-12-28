# Branch rules

How changes reach a repository's default branch. The first two sections apply to
every active public repository.
[`runtime`](https://github.com/ComlineProject/runtime) is stricter: the sections
named after it are its own.

## Every change

- Goes through a pull request, the admin's too. Nobody pushes to the default
  branch directly.
- The default branch can't be deleted or force-pushed.
- Needs no approval, except in `runtime`.

The `default branch` ruleset enforces this, and nobody can bypass it. `runtime`
has the same rules in two rulesets of its own, `main: required checks` and
`main: code-owner review`.

## Required checks

- A pull request merges only when every required check passes: the
  `default branch: required checks` ruleset. brand has no checks to require.
- The admin may merge without them, through a pull request only. It's for a
  check that can't run, such as one that [gets no Mac](#macs), not for one that
  fails.
- A check is required only if it runs on every pull request. One that a path
  filter skips never reports, and would block the merge.
- A renamed or removed job has to be changed in the ruleset too, or every pull
  request waits for the old name.
- The branch doesn't have to be up to date with the default branch.

## Required checks: `runtime`

Nobody can skip these, admins included, and the branch has to be up to date
with the default branch, so the checks ran against what it merges into.

- `ci / test (…)`: build and test, on Linux (x86-64 and Arm), Windows and macOS.
- `lint / actionlint`: the workflow files.
- `wasm32 core`: the core builds for `wasm32` without `std`.
- `ffi`: the C ABI.
  - `comline.h` matches its source.
  - The conformance vectors pass through it from Rust, from C (static,
    dynamic, sanitized) and from Node (`wasm32`).
- `ffi miri`: the C ABI's tests under Miri.
- `fuzz / fuzz (…)`: 60 seconds for each of the runtime's
  [fuzz targets](../reference/conformance/fuzzing.md#targets).
- `bench / instruction-count gate`: no benchmark, the core's or the C ABI's,
  grows more than 1% unless the pull request accepts it.

## Macs

- Pull requests are tested on Intel Macs. GitHub has too few Apple silicon ones,
  and cancels a job that doesn't get one, which would block the pull request.
- Apple silicon is tested once a week, by `toolchains.yml`, in `runtime`, core,
  generation, cli, language-server, formatter, comline-rust and
  comline-typescript. So are Rust's beta and nightly. A failure opens an issue.
- So a problem that only Apple silicon has can reach the default branch, and be
  found up to a week later.

## The `reports` branch: `runtime`

- Holds the latest of each [report](../reference/conformance/reports.md):
  `rust.bench.json`, `rust.fuzz.json`, `rust.size.json`, `rust.coverage.json`,
  `rust.compile.json`, and the conformance claims, `rust.claims.json` and
  `c-abi.claims.json`. The docs fetch the first two each time the site builds,
  and the Observatory reads them all.
- Can't be deleted, force-pushed or given a merge commit, by admins either:
  the `reports branch` ruleset. core, generation, cli, language-server,
  formatter, simulator, comline-rust, comline-typescript and comline-vscode
  have the same one.
- Written only by CI: the bench, fuzz and reports workflows, on every push to
  the default branch or a manual run. Never by a pull request's run. The
  ruleset doesn't enforce this.
- One commit per publish, so its history is the series. A wrong report is
  corrected by publishing another on top.

## Review: `runtime`

- A pull request needs one approval, from the code owner where it touches an
  owned file.
- A push after approval dismisses the approval.
- The admin may merge without review, through a pull request only.

## Owned files: `runtime`

Listed in [`.github/CODEOWNERS`](https://github.com/ComlineProject/runtime/blob/main/.github/CODEOWNERS):

- `.github/`, all of it: the workflows, their scripts, and `CODEOWNERS`.
- `runtime/core/benches/accepted-regressions.yaml`: the ledger, with the
  benchmarks' limits and the accepted regressions.

## Accepting a regression

- Append an `accepted` entry to
  `runtime/core/benches/accepted-regressions.yaml`: the pull request's number,
  the benchmark, the metric, the maximum growth, the reason.
- It counts only for that pull request, only for that benchmark, and only up
  to that growth.
- An entry that isn't needed fails the gate. Existing entries can't change.
- Renaming or removing a benchmark needs a `removed` entry; a renamed one
  is compared with its old count.
- The failing job's summary prints the entry to paste.
