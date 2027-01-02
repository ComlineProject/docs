# Proposals

Ideas for the project from authors and contributors, triaged for fit. A proposal
captures a direction and its trade-offs. Once the team commits to one, the
rationale and rollout move to a [Design](../design/index.md) record and the
proposal is marked **accepted**.

## How a proposal is written

Each page opens with a `Status:` line, house style — a status in bold followed by
` · `-separated notes:

- **draft** — being written, not yet up for discussion
- **under discussion** — open for feedback
- **accepted** — the team is going this way; see the linked Design record
- **implemented** — accepted and shipped; the page says where what shipped
  differs from what it proposed
- **rejected** / **superseded** — with a note saying why, and by what

Proposals may **compete**: two pages proposing different answers to the same
question. They are grouped together below and stay open until one is accepted;
the others become rejected or superseded with a one-line reason.

## By area

### [Runtime & codegen repository organization](repo-organization/index.md)

How the per-language surface — codegen, libgen, runtime — is split across
repositories. Two competing proposals, read to the same shape:

- [Proposal B — split by language](repo-organization/split-by-language.md) — one
  repo per target holds that language's codegen, libgen, and runtime together.
  ***accepted*** — adopted directly by the design record.
- [Proposal A — split by concern](repo-organization/split-by-concern.md) —
  `generation` stays one repo; `runtime` graduates heavyweight language runtimes
  to their own repos. *rejected — superseded by B; kept for the reasoning.*

Org-wide decision record:
[Design → Runtime & generation repository structure](../design/runtime-repo-structure.md).

### [How generators are built](codegen-architecture/index.md)

Whether generation stays hand-written Rust that pushes strings, and what the
alternatives are worth. Five proposals, read to the same shape:

- [Proposal A — a shared resolution kernel](codegen-architecture/resolution-kernel.md)
  — a symbol/module layer in `comline-codegen`; generators map a resolved
  model to syntax. ***implemented*** — generators share it in `generation/codegen`.
- [Proposal B — templates](codegen-architecture/template-rendering.md) —
  per-language template files replace `push_str`. *under discussion —
  complementary to A, not a substitute.*
- [Proposal C — syntax trees](codegen-architecture/syntax-tree-emission.md) —
  build an AST per target and pretty-print it. *under discussion — one cheap
  component recommended, the whole not.*
- [Proposal D — target-language plugins](codegen-architecture/target-language-plugins.md)
  — `protoc`-style: each generator is a program in its own language. ***implemented***
  — a stdio protocol, native or WASI `.wasm`, so the playground can run it;
  naming a generator by a registry package waits for the registry.
- [Proposal E — adopt an existing model](codegen-architecture/adopt-existing-model.md)
  — translate Comline IR to Smithy and inherit its generators. *under
  discussion — assessed, not recommended as a basis.*

### [Shared runtime core](shared-runtime-core/index.md)

How ten or more language runtimes stay correct, conformant and fast without
writing the same logic in each. One Rust protocol core every language binds,
codecs generated from one plan, and every language proven against the Rust
reference. One proposal in stages, read in order:

- [Stage 1 — verification](shared-runtime-core/verification.md): differential
  fuzzing against the Rust reference, and benchmark gates, in every
  language's CI. ***accepted***, stage 1 in progress: the reference process,
  fuzz targets and benchmark gates are built for Rust.
- [Stage 2 — core interface](shared-runtime-core/core-interface.md): the
  handshake, envelopes and connection state machine behind a stable C ABI and
  WASM, built from one crate. ***accepted***, steps 1–3 built: the core
  changes, the C ABI at 0.1 ([reference](../reference/languages/c-abi.md)), and its
  vectors, fuzzing and benchmarks. The ABI stays `0.x` until the
  [1.0 announcement](../conduct/phases.md).
- [Stage 3 — generated codecs](shared-runtime-core/generated-codecs.md):
  native per-type codecs and protocol glue rendered from one plan in the
  codegen kernel. *under discussion.*
- [A format described by its rules](shared-runtime-core/format-rules.md): a
  custom format states its bytes as data, and needs no codec per language. Part
  of stage 3. *under discussion.*
- [Stage 4 — TypeScript on the core](shared-runtime-core/index.md#stage-4-moving-typescript):
  `Connection`, the name hash and the handshake run on the core through wasm.
  ***built.***

### Versioning

- [Schema compatibility](schema-compatibility.md): which schema changes are
  breaking, measured by the wire and by the names consumers use, with formats
  and envelopes versioned and declared by the package so the rules can depend
  on them. ***rules implemented*** (from the wire entries' profile facts, with
  dependencies by reach); facts per version and `comline.handshake@2` to come.
- [Language target versions](target-versions.md): what the version in
  `rust#1.70.0` means, how it picks a generator, and how feature support and
  output depend on it, proven by conformance at each version where they
  change. ***implemented***.
- [Platforms](platforms.md): a package declares the devices and links its
  messages have to fit, each by its largest message, and the build proves it. A
  change that drops support for one stops the build until its author writes
  why, and the release sums up what's lost and asks. Adds a "platform fit"
  guarantee, given up with `@waives`. *accepted (2026-12-23), not implemented;
  tracked in core#373. A limit on the total for structs that hold themselves is
  a draft.*
- [Targets](targets.md): what generated code runs on. A target says what it has, a
  generator says what each feature needs, and `comline` compares them before
  writing any code. *accepted (2026-12-31), not implemented; discussed in
  docs#313.*
- [Dependency pins in generated code](dependency-pins.md): how a build that
  uses generated code gets exactly one copy of each Comline runtime package,
  by construction: one Comline dependency per generated package, versions
  instead of git revs from 1.0, the emitted version read from the build, and
  CI checks. *under discussion*; raised by
  [comline-rust#144](https://github.com/ComlineProject/comline-rust/issues/144).

### Extensibility

- [Extending the call system](extensibility.md): how developers bring their own
  wire formats, envelopes, transports and dispatchers, with official wire entries
  defined through the same public mechanism as third-party ones, and generators
  outside the CLI over one stdio protocol. ***implemented***; registry names
  wait for the registry.
- [Config keys as language items](typed-config.md): each `config.idp` key
  declared once, as a typed field that reading, errors and editors follow from; a
  name such as `std::publish::MAINSTREAM_REGISTRY` as a reference to a declared
  item, resolved as a schema's names are; and the same references for
  annotations. ***built***, except annotations and a package's own items.

#### [Marking a given-up guarantee](guarantee-marker/index.md)

How a schema marks an extension that gives up one of Comline's guarantees
between peers, the role `unsafe` plays in Rust. Four competing proposals, read
to the same shape, and a fifth that revisits the chosen one's name:

- [Proposal C — `@unverified`, one marker](guarantee-marker/unverified.md):
  core infers which guarantees are affected. ***implemented***, with the
  consumer's acceptance recording that set.
- [Proposal A — `@waives`, per guarantee](guarantee-marker/waives.md): names
  each guarantee given up. *rejected: repeats what core computes.*
- [Proposal B — `@assumes`, per guarantee](guarantee-marker/assumes.md): names
  what the author assumes holds instead. *rejected: same, and its direction can
  be misread.*
- [Proposal D — keep `@unchecked`](guarantee-marker/unchecked.md): the original
  name. *rejected: says neither who nor what.*
- [Proposal E — `@waives`, one marker](guarantee-marker/waives-one-marker.md):
  C's marker under A's word, for what the author does. It also lifts a default
  maximum where it's written right on the type. ***accepted*** 2026-12-23, not
  built yet.

#### [A shared vocabulary](shared-vocabulary/index.md)

One catalog of the names several programs agree on (wire entries, guarantees,
facts and their values, conformance features, annotations, diagnostic codes,
CI targets), with sets as queries over it, read by core, the runtimes, the
generators, the language server, the Observatory and the docs. Two parts,
read in order:

- [The catalog](shared-vocabulary/catalog.md): entries, kinds, sets,
  relations, and where the catalog lives. *accepted 2026-11-12; the
  `specification` repository holds it, and core and the runtime read it.*
- [Granular `@unverified`](shared-vocabulary/granular-unverified.md): an
  optional keyed form naming each guarantee with its own reason, at the
  scope that guarantee has, checked against what core computes. Revisits part
  of the guarantee-marker decision. *accepted 2026-11-12; not built yet.*

#### [Migrating stored IR across format versions](ir-migrations/index.md)

How the version history in `.comline/` survives a change of the IR format
instead of being deleted: each format written down, a migration as a chain of
total, deterministic steps over frozen copies of the formats that write what an
old format never recorded as an explicit unknown, a new store verified beside
the old one before it replaces it, and a proof (a corpus of real stores built by
the historical cores, an equivalence against a fresh build, differential
property tests and a CI gate) that fails a format bump without its step.
Seven parts, read in order: [the formats](ir-migrations/formats.md),
[steps](ir-migrations/steps.md),
[running a migration](ir-migrations/running.md),
[proving it](ir-migrations/proof.md),
[hashes, pins and history](ir-migrations/hashes-and-history.md),
[beyond the local store](ir-migrations/beyond-the-store.md) and
[format 4 as the first client](ir-migrations/format-4.md). *accepted 2026-11-13; the
migration system and its proof are built
([core#268](https://github.com/ComlineProject/core/issues/268)); format 4 is not
([core#319](https://github.com/ComlineProject/core/issues/319)).*

#### [Own schemas, provenance and dependency groups](use-paths-and-groups/index.md)

How a `use` path says where a schema comes from, and how a package's dependencies
are organised. A package's own schemas are reached only through `package::`,
`parent::` or `self::` (an error at once, with a quick fix), so an absolute first segment always means `std` or a dependency; each
compiled schema records its provenance (the package, a named dependency, or
`std`) instead of tools inferring it from the namespace's spelling, which is an
IR format change; dependencies take an optional `group` that is presentation
only and moves no hash; and a file's imports have a default order (`std`, the
package's own, dependencies by group) configurable in `comline.toml`'s `[format]` table. Four
parts: [relative paths](use-paths-and-groups/relative-use.md),
[provenance](use-paths-and-groups/provenance.md),
[dependency groups](use-paths-and-groups/dependency-groups.md) and
[import formatting](use-paths-and-groups/import-formatting.md). *accepted 2026-11-15; related
to [core#277](https://github.com/ComlineProject/core/issues/277) and
[core#268](https://github.com/ComlineProject/core/issues/268). Built: a bare own-schema path as an error
(core#285) and [qualified references](use-paths-and-groups/relative-use.md#qualified-references) (core#297).*

#### [A name is a package and a path](use-paths-and-groups/package-and-path.md)

What a compiled schema stores for a type in another schema: which package it's in, and the path inside that package,
instead of one text whose first word can be either a folder or a dependency. A schema can then be named like a
dependency, and what else the dependency graph holds never renames a package's schemas or stops its build. In generated
code, inlined dependencies go under `deps`. Part of IR format 4. ***accepted*** 2026-12-31, nothing built.

### Connections

- [Connections](connections.md): what a connection carries beyond one client
  calling one server: calls in both directions on a transport-independent core,
  per-connection state and interceptors, several protocols per connection.
  *accepted; calls both ways, several protocols, async codegen and JSON-RPC on a connection built; interceptors and the `duplex` check are not.*
- [Package wire defaults](package-wire-defaults.md): a `wire` key in
  `config.idp` for the package's envelope and format, `comline.call@2` as the
  built-in envelope, a new packed C-struct-like format `comline.packed@1` as the
  built-in format, and a generated `Services` struct with a package-level
  `serve`. ***implemented.***

- [Return forms](return-forms.md): one-way, acknowledged (`-> ()`) and value
  returns, and quiet calls (errors only) as a future form; which each envelope
  and transport supports, checked at build, and `()` only as a return.
  ***accepted***, not implemented.
- [Errors](errors.md): an error lists its variants, and a function raises at most
  one error, instead of a list of errors with one failure each. The message is
  optional text for whoever reads a log, never sent. Errors and variants get
  fixed numbers, so a small device logs a few bytes and a tool adds the words.
  *under discussion; the outline agreed 2026-12-24, nothing built.*
- [Transports](transports.md): optional transport declarations, per connection, by a
  schema's author and its consumer, with profiles stating each transport's largest
  message and whether it loses, reorders or duplicates; a "transport fit"
  guarantee checked only where declared. A connection with handles has to declare
  one, and a transport that can't carry them is refused. Every transport is proven by
  the same tests, which Comline writes. *draft, partly decided; [Platforms](platforms.md) replaces the part about size.*
- [Secure channels](secure-channels.md): TLS under the transport, with framing
  generic over the byte stream; `comline.sealed@1`, Noise end to end through
  relays; a stack of security layers reporting verified credentials, an identity
  resolver that also authorizes, and requiring a secure channel, end to end by
  default. Compression and group sealing split out. *accepted (2026-12-17), not
  implemented; tracked in runtime#148.*
- [Observing connections](observing-connections.md): a read-only `Observer`
  on connections, compiled away when absent, with observations at every layer
  and no clock in the runtime; counters, events and payloads as tiers, payloads
  only on request; the shared core produces them for every language, which
  drain them through the ABI; a [`comline.trace@1`](comline.trace@1.md) format
  the CLI converts
  (Perfetto, pcapng), a running process followed live through shared memory, for
  a viewer or Prometheus, live OpenTelemetry and `tracing` export, and the
  playground, CLI and observatory reading them. Takes over the passive uses of
  interceptors. *accepted (2026-12-20); observers, the recorder and following a
  process are built for Rust; tracked in runtime#156.*
- [Sharing a blocking connection](shared-blocking-connection.md): many threads
  calling the peer over one blocking connection. Providers on the blocking
  `Connection` become `Send`, as on the async driver; a blocking handle, the
  `AsyncHandle`'s twin, runs the connection on its own thread; and meanwhile the
  guide's owner thread runs closures instead of a request enum. *under
  discussion; parts 1 and 3 tracked in runtime#165 and docs#245.*
- [Cancellation, limits and handles](cancellation-limits-handles.md): what a
  call needs before Comline runs over IPC: a cancel frame and fault reasons in
  `comline.call@4`, limits on unanswered calls, a signal to a handler whose
  caller is gone, and handles beside a frame's bytes. *under discussion.*
- [Envelopes](envelopes.md): renaming the framing layer to **envelope**, since
  "framing" means stream delimiting everywhere else, and the `datagram@N`
  family to `comline.call@N`, since it isn't tied to UDP. The handshakes become
  `comline.handshake@N` and the format `comline.packed@N`, so Comline's own
  wire entries share the `comline.` prefix, and a reply's envelope becomes its outcome. A full rename, with no
  deprecation. ***accepted*** 2026-12-07, not implemented.
- [Named connections](named-connections/index.md): letting one package declare
  several named sets of protocols, each generating its own `Services`, `serve`
  and `connect`, against keeping one connection per package and one package per
  application. Four options (the status quo, sets in the manifest, sets in the
  IDL, a world-like declaration) and prior art from protoc, gRPC, Thrift,
  Cap'n Proto, Smithy, WIT and FIDL. Develops the declared set that
  [Connections](connections.md#several-protocols-on-one-connection) left
  unbuilt. *smaller step accepted (2026-11-15) and built (2026-11-27), sets taken up
  2026-11-27 and being built (epic core#300): a Hello built from what is provided,
  and `Services` that take a subset; an `@connection` annotation, package-owned, a
  constraint, with per-set wire entries in a `connections` table in `config.idp`.*

#### [A dependency's protocols on a connection](dependency-protocols/index.md)

Which numbers address a dependency's protocol on a connection, and which
version the handshake checks it against. ***Decided*** 2026-11-14: A and C,
with Part 1, and step 0 (a protocol the package doesn't reach isn't
addressed):

- [Part 1 — what envelopes and handshakes state](dependency-protocols/capabilities.md):
  new profile facts for how a frame names its protocol, whether it marks
  one-way calls, and how many packages a handshake covers; `limits` for the
  caps an encoding's bytes impose; the capabilities they derive, and what
  changing an encoding implies. ***accepted.***
- [Proposal A — several packages on one connection](dependency-protocols/multi-package-connection.md):
  `comline.handshake@3` lists each package with its own id, version and numbers, and
  binds a connection number per protocol, which
  [`comline.call@4`](dependency-protocols/comline.call@4.md) addresses calls by in a
  fixed-width header. Dependency protocols join by `use`. ***accepted***, the
  defaults from the next edition.
- [Proposal B — the consumer's numbers](dependency-protocols/consumer-numbers.md):
  the consumer's history numbers each dependency protocol it carries.
  *rejected as a default: a second identity per protocol.*
- [Proposal C — a connection per package](dependency-protocols/connection-per-package.md):
  each package on its own connection. ***accepted***, complementary to A: for
  differing wire entries and isolation.

### Systems

- [IPC](ipc.md): interfaces between processes on one machine: IPC transports,
  typed handles (files, shared memory, endpoints to call or serve), the peer's
  identity as the OS reports it, and peers that die. Proven first against
  user-space drivers. *draft.*
- [Comline for systems software](systems-software.md): drivers and kernel
  interfaces. User-space drivers first through IPC; then an exact-layout
  format and target constraints (no allocation, no floating point, no
  panics); hardware protocols and kernel code later. *draft; scope decided.*
- [Target tiers](target-tiers.md): which platforms the runtime and generated
  code are checked on, and how strongly. Tier 1 gates every pull request;
  Tier 2 is proven on every push to `main` but blocks nothing; a claim is a
  target and a feature set. Raised by the runtime not building without atomic
  read-modify-write. *draft.*

### Packet protocols

- [Packet dispatch](packet-dispatch/index.md): message-oriented packet protocols
  (families, explicit ids, phases, `@provider` for direction), with addressing
  in the schema, generated dispatch tables, and an official configurable
  envelope. *under discussion, partly decided.*

#### [Function ids](function-ids/index.md)

How an explicit function id is written. Two competing proposals:

- [Proposal A — an `@id` annotation](function-ids/annotation.md).
  ***accepted***, with assignment on build and a reuse guard.
- [Proposal B — a prefix on the declaration](function-ids/prefix.md), from the
  2024 proposal. *rejected.*

#### [Phase syntax](phase-syntax/index.md)

How phases are written. Two competing proposals:

- [Proposal A — an enum plus annotations](phase-syntax/enum-and-annotations.md):
  phases are an ordinary enum; `@phase` and `@transition` on the declarations.
  ***accepted.***
- [Proposal B — a `phase` block](phase-syntax/phase-block.md): a new
  declaration lists each phase in one place. *rejected: a new construct and a
  second table.*

#### [Values of any type](typed-values.md)

Writing an enum's variant, a struct or a list wherever a value of that type is
expected: a field's default, a constant, an annotation and `config.idp`. In four
steps, starting with defaults, which generated code ignores today.
*under discussion.*

#### [Tagged unions](tagged-unions/index.md)

Whether "one of several shapes, with a tag" is a feature of `enum` or of
`union`. Three competing proposals, *under discussion*:

- [Proposal A — a `union` declaration](tagged-unions/union-declaration.md):
  members written like struct fields, tagged with `@id`. *leaning.*
- [Proposal B — enum variants that carry data](tagged-unions/enum-variants.md),
  as in Rust and Swift.
- [Proposal C — both](tagged-unions/both.md).

#### [What an enum is](enums.md)

A variant has a name and a number, its position unless `@id` states it, so the
schema file alone decides what is sent. When the build warns, what a variant is in
each language, and what editors show. *under discussion.*

#### [Bounds on types](type-bounds/index.md)

How a size limit is written on a type (`Order[max 100]`, a string of at most 64
characters), what a string bound counts, and which types take one. Four
competing proposals, ***decided: D*** (2026-11-02; the
[Design record](../design/type-bounds.md), [core#98](https://github.com/ComlineProject/core/issues/98);
the language side is shipped and documented in the
[guide](../guides/idl/types.md#bounds), the runtimes' checks are next):

- [How bounds work](type-bounds/model.md): which types take a bound, where it
  can be written, where it comes from, and what each part of Comline does with
  it. ***accepted***, with D.
- [Proposal A — `string(..n)`](type-bounds/parentheses.md). *rejected.*
- [Proposal B — `string<..n>`](type-bounds/angle-brackets.md). *rejected.*
- [Proposal C — bounds as annotations](type-bounds/annotation.md): `@length`,
  `@items`. *rejected.*
- [Proposal D — a maximum only](type-bounds/max-only.md): `Order[max 100]`;
  strings are [arrays of `char`](type-bounds/char-strings.md), so
  `char[max 64]`; minimums stay with validators. ***accepted.***

#### [Validator checks](validator-checks.md)

What a validator can check, where its check runs and what a failure reports:
rules that compare a struct's fields, sets of characters, validators on arguments
and returned values, decoding that stops at the first failure, and checks that
allocate nothing. *under discussion; the outline agreed 2026-12-24, what a validator
promises 2026-12-31, nothing built.*

### Performance

- [Validator benchmarks](validator-benchmarks.md): what running a validator
  costs against decoding alone and against a check inside the decoder;
  definitions shared in the runtime's corpus, measured in each generator's
  repository, gated like the runtime's benchmarks. *draft.*

### Tooling

- [Offline and air-gapped use](offline/index.md): how Comline works with no
  internet access, on an offline machine, in an isolated build network, in an
  air-gapped deployment, and when bringing the tooling itself in. Two parts:
  [fetching](offline/fetching.md) (on demand with a hard offline switch,
  package settings that only tighten, when a hash is mandatory) and
  [supplying dependencies and tooling](offline/supply.md) (several sources per
  dependency, a shared cache, vendoring, mirrors, bundles, release artifacts).
  *draft.*
- [Components](components.md): generators as WASM files with a name, version and
  hash, in one store per machine that the CLI and the language server share; the
  exact generator each declared language was proven with, frozen in
  `config.idp`; and debug symbols that are optional online and always included
  offline. ***accepted***, stripped releases and wasmi built.
- [Trusting components](component-trust.md): someone else's component is unsafe
  until you trust it by hand, at a level you choose; your own builds are linked
  once; and a program that a project names by its path is asked about per project.
  ***accepted***, not built yet.
- [The registry](registry.md): plain files to read from, a Comline identity that
  other services link to, publishing from a repository's CI, and companies'
  own registries. *under discussion; the main points agreed 2026-12-31, hosting and
  [schema packages](registry.md#schema-packages) open, nothing built.*
- [Consumer configs outside the package](consumer-configs.md): a
  `comline.toml` names the package it configures (`.` when it names none), so
  each consumer keeps its own settings in its own tree; and workspaces, a root
  file listing its members' files or writing them inline. *under discussion.*
- [Project dashboard](project-dashboard.md): a separate static site where the
  benchmark, fuzzing, conformance, size, coverage and CI results of every
  repository can be watched over time, and any published versions compared;
  each repository publishes to its own `reports` branch. ***accepted*** —
  `observatory`, all four stages shipped.
- [Automatic documentation](auto-documentation/index.md) — an optional tool that
  documents a user's own schemas and packages — their structs, enums, protocols,
  errors — from the IR and its docstrings, with the CAS supplying per-version
  docs and a generated changelog. ***accepted*** — a JSON doc model with
  external renderers, configured in `comline.toml` only. A follow-up,
  [links, the overview and highlighting](auto-documentation/links-overview-highlighting.md),
  is a *draft*.
