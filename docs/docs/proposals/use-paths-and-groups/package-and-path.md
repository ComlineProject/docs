# A name is a package and a path

Status: **accepted** · [decided](#decided) 2026-12-31, nothing built · Follows up
on [provenance](provenance.md), and [revises](#what-it-revises) four decisions ·
Changes the frozen IR, as part of [format 4](../ir-migrations/format-4.md)

**The question:** a compiled schema names types in other schemas. What does it
have to store, so that a name means the same to everyone who reads it, and
nothing else in the dependency graph can change it?

## Where things stand

- **In a schema file, a path says whose type it means.**
  `package::shared::users::User` is the package's own, and `shared::users::User`
  is from the dependency `shared`.
- **Once compiled, it doesn't.** Core drops the `package::`, so both are stored
  as `shared::users::User`.
- **A dependency's names depend on who uses it.** They're stored under the name
  that this package gives the dependency. The schema that `shared` itself calls
  `geo` is `shared::geo` in one package, and `common::geo` in another that calls
  the same dependency `common`.

These are the schemas a version stores for an app that uses `shared` and `base`,
and gives `base` the name `units`. `shared` uses `base` too, and calls it
`base`:

```
schema_0        api           uses shared::geo::Point
schema_1        shared::geo   uses units::x::User
schema_2        units::x
dep_shared/
    schema_0    geo           uses base::x::User
    schema_1    base::x
dep_units/
    schema_0    x
```

`shared` is in there twice: once as it compiled itself, and once with its names
rewritten for this app.

[Provenance](provenance.md) records which package a *schema* came from, but not
which package a *name inside it* leads to. Whoever reads a name still has to
work that out, from its first word and the list of dependencies. Core and both
generators each try it in two steps: first inside the package that the schema
came from, then as the name is written.

## What goes wrong

All of these were run on core `1b40b27` and the generators that go with it:

| What happens | What comes of it | What it should be |
|---|---|---|
| A type moves from the package's folder `shared` into a dependency it calls `shared` | a patch, though `use app::shared::users::User` no longer builds for anyone | major |
| A package calls its dependency `common` instead of `shared` | major | a patch, as for [any change to the dependencies](../../reference/versioning.md#manifest-configidp-changes) |
| A dependency gives one of *its* dependencies another name | major for every package that uses a type built on it | a patch |
| A package without a folder `shared` writes `use package::shared::users::User` | it gets the type of the dependency `shared` | an error |
| Two dependencies use different packages, and both call theirs `base` | the app doesn't build, and nothing in its own files can fix that | it builds |
| A package has a folder `base`, and one of its dependencies starts to use a package it calls `base` | the package no longer builds | it builds |
| An app links `shared`, and gives `base` the name `units` | the generated crate doesn't compile: "`shared` was generated from another version of its schema `geo`: generate it again" | it compiles |

In the first three, the protocols have the same shape hashes before and after.
The first has a fix of its own in
[core#422](https://github.com/ComlineProject/core/pull/422).

And some rules are only there so that the guess comes out right:

- A schema can't be named like a dependency or `std`
  ([core#256](https://github.com/ComlineProject/core/pull/256)), nor like a
  package that only a dependency uses
  ([core#345](https://github.com/ComlineProject/core/issues/345)).
- A name stands for one package in the whole graph
  ([core#296](https://github.com/ComlineProject/core/issues/296)).
- If this package gives `base` the name `units`, a dependency that uses `base`
  can't have a folder `units` of its own.

## Decided

On 2026-12-25:

1. **A package refers to itself with `package::`,** as in Rust. So a folder
   named like a dependency is fine, and isn't refused.
2. **Generated code has no `package` in its paths.** The package's own modules
   stay where they are, and a dependency's get a place of their own.

On 2026-12-31:

1. **A compiled name stores the package and the path separately,** as described
   below. The four decisions that this [revises](#what-it-revises) change with it.
2. **Inlined dependencies go under `deps`.** Linked crates are already written to
   a folder with that name.
3. **Two different packages with the same name can't both be inlined,** since both
   would be `crate::deps::base`. Only inlining refuses that, and the error says to
   link them. TypeScript can't link yet, so there it has no way around it for now.
4. **It's part of format 4,** together with provenance
   ([core#319](https://github.com/ComlineProject/core/issues/319)).
5. **The old paths of inlined code stop working at once,** since nothing is stable
   before 1.0.

The rest of this page is how that works.

## A name has two parts

**Which package** it's in, and **the path inside that package**. Rust does the
same: the name that a `Cargo.toml` gives a crate only matters while paths are
looked up, and what's compiled refers to the crate and a path in it.

| Written in `app` | Package | Path |
|---|---|---|
| `package::shared::users::User`, or the same through `parent` or `self` | this one | `shared::users::User` |
| `shared::users::User` | the dependency `shared` | `users::User` |
| `std::http::Request` | `std` | `http::Request` |

- **The package is one of the three that provenance has:** this one, a
  dependency by its name in `config.idp`, or `std`.
- **Every path to another schema is stored this way:** in a `use`, a type, a
  constant, a validator and its arguments, an `assert`, and an error that
  another schema declares. A bare name, such as `User` after a `use`, stays as
  it is.
- **A schema's namespace is its path inside its package.** The `src/geo.ids` of
  `shared` is `geo` for everyone.
- **Core works it out once,** while it compiles and still knows. After that,
  nobody reads a package out of a path's first word.
- **Schema files don't change.**

## A dependency stays as it compiled itself

It's stored once, with its own dependencies inside it:

```
schema_0            api     uses (shared, geo::Point)
dep_shared/
    schema_0        geo     uses (base, x::User)
    dep_base/
        schema_0    x
dep_units/
    schema_0        x
```

- **A name is looked up in the package it's written in.** The `base` in `geo` is
  what `shared` calls `base`. The app can call that package `units`, or not know
  about it at all.
- **Nothing is rewritten** for the package that reads it.
- **Nothing is stored twice.** The store keeps equal content once, so `dep_base`
  and `dep_units` are one tree.
- **Two different packages can both be called `base`,** since each name leads to
  its own.
- **`std` is stored the same way,** as one more package.

## Comparing two versions

- **A package's own schemas are compared with its own,** and a dependency's with
  those of the same dependency.
- **Two dependencies are the same package when their
  [`id`](../../reference/package/manifest.md#keys) is the same,** whatever
  they're called. If one has no `id`, or a version has the same `id` twice, the
  name decides, as it does today.
- **Two names are equal when both parts are.** So giving a dependency another
  name isn't a change, and moving a type into another package is one.
- **[IR hashes and
  pins](../ir-migrations/hashes-and-history.md#the-hashes-that-depend-on-the-ir)
  still cover what's stored,** but that no longer depends on who reads it. An
  app works out the same hash for `geo` as `shared` does, which is what a linked
  crate is checked by. They change once, with the format.
- **Shape hashes don't change,** because they hold no names.

## Generated code

| In Rust | Today | Proposed |
|---|---|---|
| the package's own `src/shared/users.ids` | `crate::shared::users` | `crate::shared::users` |
| `src/users.ids` of the dependency `shared`, inlined | `crate::shared::users` | `crate::deps::shared::users` |
| the same, [linked](../../design/generation.md#dependencies-inlined-or-linked) | `::shared::users` | `::shared::users` |
| `http` of `std`, inlined | `crate::std::http` | `crate::deps::std::http` |

- **It's always `deps`,** not only when two names clash. Otherwise a new
  dependency could move a module that was already there.
- **`deps` is reserved.** A file or folder directly in `src` can't have that
  name, just as it can't be called `lib` or `main` today. That's one fixed word,
  instead of the name of every package in the graph.
- **Nobody confuses the two.** That was the [reason to keep refusing
  them](provenance.md#what-the-guard-becomes), and now the path tells them
  apart.
- **Each package is one module,** however many dependencies use it. It's called
  what this package calls it, or else by the first name it has in the graph, as
  today.
- **TypeScript does the same with folders:** `deps/shared/users.ts`.

**What this costs:** code that uses an inlined dependency has to change its
paths once, and a package with a `deps` directly in `src` has to rename it.

## From format 3

- **Going up is exact for every version built since 2026-11-11.** Since
  [core#256](https://github.com/ComlineProject/core/pull/256), a stored first
  word can only mean one thing. In an older version it can be ambiguous. Such a
  name is marked `unknown`, as [decided for
  provenance](provenance.md#which-format).
- **Going back down needs today's rewriting.** Format 3 holds a dependency's
  schemas a second time, under this package's names, so the step has to keep a
  frozen copy of the code that writes them.
- **It's in the same format as provenance.** Otherwise every stored name would
  change twice, and provenance per schema would be built only to be replaced.

## What it revises

| Decided | When | With this proposal |
|---|---|---|
| A schema named like a dependency, or `std`, is refused ([provenance](provenance.md#what-the-guard-becomes)) | 2026-11-15 | it's allowed |
| Inlined code stays at `crate::<dependency>::…`, and linking is the way out of a clash ([generation](../../design/generation.md#dependencies-inlined-or-linked)) | 2026-12-09 | it moves to `crate::deps::<dependency>::…`, and there's no clash |
| One name, one package in the whole graph ([core#296](https://github.com/ComlineProject/core/issues/296)) | 2026-12-16 | only among packages inlined into one crate |
| A package that only a dependency uses is inlined next to the others, with its names rewritten, and a schema can't be named like it ([core#345](https://github.com/ComlineProject/core/issues/345)) | 2026-12-16 | it's next to the others in `deps`, nothing is rewritten, and a schema can |

**All four stay until the new format is there.** With today's names, core would
take one package's type for the other's: with the refusals simply taken out, it
got 11 of 19 test packages wrong.

## Other ways

- **Provenance per schema, and nothing more.** That's what was accepted before. It
  fixes the first row of [the table](#what-goes-wrong). The names inside a
  schema are still guessed.
- **`package::` in front of the package's own names, only where they clash.**
  With a prototype of this, all 19 test packages came out right. But adding a
  dependency later renames schemas that were there before, which is a major
  change for nothing.
- **`package::` in front of all of its own names.** Adding a dependency then
  changes nothing, but a dependency's names still depend on who uses it. The
  second, third, fifth and seventh row stay.
- **A dependency's `id` in each name,** instead of what this package calls it.
  But a package at an older commit may have no `id`, and nobody could read a
  stored schema without looking up what each `id` stands for.
- **`deps` only where names clash.** Then a new dependency moves modules, which
  is the same mistake again, in generated code.

## Rollout

1. **specification:** the case `imports/own-schema-named-like-dependency` is
   accepted instead of refused, and each row of the table gets a case.
2. **core:** the format and its step, looking names up by package, the
   comparison, and messages that print a name the way a schema writes it.
3. **generation:** the request lists packages, each with its schemas and its own
   dependencies. Today it has one list of schemas, and
   [provenance](../../reference/generator-protocol.md#generate) keyed by
   namespace, which can't hold two schemas called `shared::users`.
4. **comline-rust and comline-typescript:** `deps`, and no more guessing.
5. **CLI and language server:** the new core. The editor's own check for a
   schema named like a dependency goes.
6. **docs:** [Dependencies](../../guides/packages/index.md#dependencies), [What
   Rust output looks
   like](../../guides/codegen/generating-code.md#what-rust-output-looks-like)
   and the [generator protocol](../../reference/generator-protocol.md#generate).

Two more rows can be fixed before that: `package::` can look only at the
package's own files, and a linked crate can be checked by the hash from the
dependency's own compile.

Related: [core#319](https://github.com/ComlineProject/core/issues/319) (format
4), [generation#175](https://github.com/ComlineProject/generation/issues/175)
(where a dependency's generated code goes) and
[core#277](https://github.com/ComlineProject/core/issues/277) (a dependency's
protocols on a connection).
