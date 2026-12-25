# Intermediate Representation

When a schema is compiled, it is lowered to an **Intermediate Representation**
(IR): a flat, structured, language-neutral form of everything the schema
declares. The IR is the thing every later stage works on — it is what gets
stored, versioned, diffed and fed to code generators. Nothing downstream ever
looks at `.ids` source again.

## What it contains

A compiled schema becomes a sequence of **frozen units** — one per declaration:

- `Namespace` and `Import`: where the schema sits, and what it brings in
- `Struct`, `Enum`, `Error`, `TypeAlias`, `Constant`: the data shapes, with
  their fields or variants, structured types, defaults and annotations
- `Protocol`: its functions, with typed arguments, returns and the errors each
  raises
- `Validator`, `Settings`: checks, and the schema's settings blocks

The package manifest lowers to units too (`SpecificationVersion`, `Dependency`,
`CodeGeneration`, `PublishRegistry`), so a frozen version carries both the schema
API and the declarations around it.

"Frozen" is literal: a unit is immutable once written, and it is addressed by the
hash of its content. [What's stored](cas.md#objects) has the exact layout.

## Where it goes

`comline package build` writes the frozen units into the project's
[content-addressable store](cas.md) under `.comline/`, as one commit in an
append-only chain. Each commit records a root tree (the schemas' units plus the
package's `config`, `docs` and `facts`), its parent (two after a
[reconciled merge](cas.md#branches)), an author, a timestamp, a generated
message and the package version, and a release adds its release record. The
[CAS guide](cas.md) has every field.

Because the store is content-addressed and never rewritten, any past version
stays reproducible, and two versions can be compared unit-by-unit at any time —
that comparison is what drives Comline's
[automatic versioning](../../reference/versioning.md) and `comline store diff`.

## Related design notes

- [IR freezing & the version state](../../design/ir-generation.md) — freezing
  into `.comline/`, and where versioning is defined
- [Consumer generation configuration](../../design/consumer-generation-config.md)
  — what the frozen config does and does not cover
