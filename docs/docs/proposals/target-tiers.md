# Target tiers

Status: **draft** · tracked in
[docs#228](https://github.com/ComlineProject/docs/issues/228) · raised by
[runtime#140](https://github.com/ComlineProject/runtime/issues/140) · builds
on [Comline for systems software](systems-software.md)

**The question:** which targets (platforms, as Rust's target triples name
them) Comline's runtime and generated code are checked on, how strongly, and
what a claim of support for one means, without making the regular test and
release pipeline depend on every target.

## Where things stand

- **The runtime is `no_std`-first.** Its features stack: none (`contract`
  and `comline.packed@1`, no allocator), `alloc`, `jsonrpc`, `std`, `async`,
  `tokio` ([§4.6](../design/core-target-contract.md#46-no_std-memory-and-the-performance-budget)).
- **Gating CI** (`build_test.yml`, every pull request) builds and tests on
  `x86_64-unknown-linux-gnu`, builds `no_std` with `alloc` and with
  `alloc,jsonrpc` for `wasm32-unknown-unknown`, and builds and tests the FFI
  crate on Windows, macOS (arm64) and Linux arm64.
- **Two report-only workflows go further,** on every push to `main`:
    - `targets.yml` (since 2026-12-23,
      [runtime#141](https://github.com/ComlineProject/runtime/issues/141)) builds
      the feature sets below on `thumbv6m`, `riscv32imc`, `thumbv7em`, `s390x`
      and AVR.
    - `reports.yml` runs the conformance vectors on `s390x`, `powerpc`, `armv5te`,
      `i586` and `wasm32-wasip1`, under emulation where it's needed.
- **Nothing says which targets are supported,** or what those results promise.
- **Checking only the gating set has already let a bug through.** With `alloc`,
  the runtime didn't compile without atomic read-modify-write
  ([runtime#140](https://github.com/ComlineProject/runtime/issues/140)).
  `wasm32` has atomics, so CI couldn't notice. On 2026-12-15, with 1.99.1:

  | Target | Lacks | none | `alloc` | `alloc,jsonrpc` |
  |---|---|---|---|---|
  | `thumbv7em-none-eabi` | an OS | ok | ok | ok |
  | `thumbv6m-none-eabi` | atomic read-modify-write | ok | **fails** | **fails** |
  | `riscv32imc-unknown-none-elf` | atomic read-modify-write | ok | **fails** | **fails** |
  | `s390x-unknown-linux-gnu` | little-endian byte order | ok | ok | ok |

  Fixed 2026-12-23: all of them build. On the two without atomic
  read-modify-write, `alloc` needs the application to say how to do one, with a
  feature of `portable-atomic`.

- **Generated code isn't `no_std` yet**
  ([comline-rust#83](https://github.com/ComlineProject/comline-rust/issues/83)),
  so only the runtime can be checked on embedded targets today.

## Tiers

Modelled on [Rust's platform support](https://doc.rust-lang.org/rustc/platform-support.html):

| Tier | Promise | Checked | Blocks |
|---|---|---|---|
| **1** | Builds, and its tests pass | Every pull request, in `build_test.yml` | Pull requests and releases |
| **2** | Builds, for the feature sets it lists | Every push to `main` and by hand, in a workflow of its own | Nothing. A failure is an issue. |
| **3** | None | Not checked | Nothing |

- **A claim is a target and a feature set,** not a target alone:
  `thumbv6m-none-eabi` builds as it is with no features, and with `alloc` only
  once the application picks a `portable-atomic` feature. Each tier lists the
  feature sets it checks per target, and what they need.
- **Tier 2 is proven, not promised.** Its results are public (the
  [Observatory](project-dashboard.md)), so a user can see that a target was
  checked and when it last passed. It never holds back a release.
- **Tier 1 is today's gating set,** written down. Nothing new is added to the
  gating pipeline by this proposal.

### Choosing Tier 2 targets

A target earns a place by what it **lacks**, so each one covers a way the
runtime could break that no other target does:

| Lacks | First target |
|---|---|
| Atomic read-modify-write | `thumbv6m-none-eabi`, `riscv32imc-unknown-none-elf` (one Arm, one RISC-V) |
| An OS (with atomics) | `thumbv7em-none-eabi` |
| Little-endian byte order | `s390x-unknown-linux-gnu` |
| 32-bit or wider pointers | `avr-none` |

Later candidate: no floating-point unit (once generated code is `no_std`, as it
decides whether `f32` and `f64` compile).

Only targets for which Rust ships a prebuilt `core` qualify, so they
need no nightly and no `build-std`. `armebv7r-none-eabi` and the like are Tier 3
until then.

**AVR is the one exception** (decided 2026-12-26). It's Tier 2 because no other
target has 16-bit pointers. `targets.yml` builds `core` for it on a pinned
nightly, and its claim says what each feature set needs:

| `avr-none` with | Needs |
|---|---|
| no features | nightly |
| `alloc`, `alloc,jsonrpc` | nightly, and a copy of `serde_core` with one constant lowered ([runtime#199](https://github.com/ComlineProject/runtime/issues/199)) |

### Moving between tiers

- **3 → 2:** it covers something the current Tier 2 doesn't lack, or a user
  depends on it, and it builds.
- **2 → 1:** a user depends on it in production, and its cost to every pull
  request is acceptable.
- **2 → 3:** it stays red past an agreed time with no one to fix it.

## What "proven" means at Tier 2

Three levels, cheapest first:

1. **Builds:** `cargo build` of the library. Catches a missing capability
   (#140) and `std` leaking into `no_std`.
2. **Links:** a small binary per target with a global allocator and a panic
   handler, as a user would build. Catches what only the linker sees, such as
   an atomic lowered to a library call the target doesn't provide.
3. **Runs:** the runtime's tests, or the conformance vectors, under emulation
   (QEMU for the microcontrollers, `qemu-user` for `s390x`). The only level
   that proves byte order end to end.

**Where it is:** `targets.yml` does 1, and `reports.yml` does 3 for `s390x`, where
byte order matters most, and for the four others it lists. **Proposed next:** 2,
for the microcontrollers.

## Reporting

- **Now:** Tier 2 builds in a workflow of their own (`targets.yml`). The Observatory's
  `runtime-ci` source reads every workflow on `main`, so it gets a pass and
  fail history with no change to the Observatory.
- **If that isn't enough:** a report kind per target and feature set, shown
  as a matrix like conformance's. Only worth it if the workflow's single
  verdict hides too much.

## With target constraints

[Target constraints](systems-software.md) say what code may do on a target
(allocation, floating point, panics, stack, `unsafe`), declared by the target
and checked by the build. Tiers say which targets are checked at all. The two
meet at Tier 2: "proven, not trusted" there is a Tier 2 job building the
generated code under each target's constraints. What a target lacks
(atomics, byte order, pointer width) belongs in that table too, as a row the
target triple decides, not the consumer.

## Open questions

- **Who answers a red Tier 2 result,** and how long it may stay red.
- **Whether release notes list Tier 2 results** at the release's commit.
- **Generated code:** its Tier 2 set once comline-rust#83 lands, and whether
  generator conformance runs per target.
- **TypeScript:** whether its targets (Node versions, browsers, Deno, Bun)
  take the same tiers.
- **Where the lists live:** in the workflows, or in the specification's
  catalog as sets, as the vocabulary is.

## What it touches

- **Runtime:** linking a binary per microcontroller target. The fix for
  [runtime#140](https://github.com/ComlineProject/runtime/issues/140) and the
  Tier 2 workflow are in.
- **Generators:** a Tier 2 set for generated code, after comline-rust#83.
- **Observatory:** nothing at first; a report kind if the verdict isn't enough.
- **Docs:** a reference page listing each tier's targets and feature sets, once
  accepted.
