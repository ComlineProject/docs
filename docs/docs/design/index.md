# Design

Design records for Comline — the *why* behind a decision and the state of its
rollout, not a usage guide. For how to *use* a feature, see the
[Guide](../guides/idl/index.md).

Each page carries a status and links the issues / PRs that carry it out.

## Decisions

- [Consumer generation configuration](consumer-generation-config.md) — where
  generated code goes and who owns that choice (`config.idp` vs `comline.toml`).
- [Multi-version generation](multi-version-generation.md) — emitting bindings for
  several historical package versions at once. *Implemented.*
- [IR freezing & the version state](ir-generation.md) — freezing into `.comline/`,
  automatic versioning, and the `comline clean` redesign. *Partly implemented.*
- [Codegen by language](codegen-by-language.md) — worked examples of one schema
  across Rust, Python, TypeScript, Luau. *Sketch.*
- [Bounds on types](type-bounds.md) — a maximum in the type, `T[max N]`, with
  strings as `char[]`: what's checked where, the wire, generated code, and the
  rollout. *Accepted; core's checks and generation's feature are in, the
  runtime and generators' checks are next.*
- [Validators](validators.md) — `validator` declarations and the `@validators`
  field annotation: the intended shape and what has to change to get there.
  *Checked at build time and run in Rust; TypeScript next.*
- [Generation](generation.md) — what codegen / libgen / runtime each mean, moving
  the generators out of `core`, and the `generation` repo de-rot plan.
  *Partly built.*
- [Runtime & generation repository structure](runtime-repo-structure.md) — how to
  keep the runtime and libgen trees from getting heavy as languages are added.
  *Decided — one repo per target language (Option E); reverses the earlier
  phased plan.*
- [The `core` ↔ target contract](core-target-contract.md) — the boundary every
  `comline-<lang>` repo builds against: schema IR, config IR, the codegen
  contract, the core-runtime API, the FFI ABI. *Draft.*
- [Playground & tutorial](playground-and-tutorial.md) — an in-browser, real-time
  compile / codegen / runtime demo, and the WASM vs compile-server question
  behind it. *Discussion.*
- [Playground simulation — Phase 1](playground-simulation.md) — wiring two
  protocol instances over `@comline/runtime`'s in-memory transport, with a frame
  inspector: the buildable plan for the "simulate machines" demo. *Built (Phase 1).*
- [Playground simulation — Phase 2](playground-simulation-phase-2.md) — many
  connections, gateway forwarding, fault injection, a virtual clock, record &
  replay, sandboxed user behaviours, and an envelope/codec comparison — on a
  Rust → WASM engine that runs the real runtime contract directly, no
  in-browser transpile needed. *Built (Phase 2).*
- [Brand assets](brand-assets.md) — `ComlineProject/brand` as the single source
  of truth for the mark and colours, and how consumers vendor a pinned copy.
  *In use.*
- [Dependency packages in the editor](editor-dependency-packages.md) — how the
  language server should resolve `use` across `config.idp` dependencies without
  fetching anything, rejecting unresolved imports, and where a `comline deps add`
  fits. *Implemented.*
