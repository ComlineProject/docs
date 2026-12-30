# Config keys as language items

Status: **implemented** 2026-12-30 in [core#437](https://github.com/ComlineProject/core/pull/437),
[core#438](https://github.com/ComlineProject/core/pull/438) and
[core#439](https://github.com/ComlineProject/core/pull/439), except
[steps 6 and 7](#steps) · Raised by
[core#386](https://github.com/ComlineProject/core/issues/386) · Builds on typed annotation values
([core#124](https://github.com/ComlineProject/core/issues/124)) and
[a shared vocabulary](shared-vocabulary/index.md)
([core#221](https://github.com/ComlineProject/core/issues/221))

**The question:** can what a `config.idp` key accepts be stated once, and can a
name written as its value be a real name, so that the compiler, the error
messages and the editors all follow from the same place?

Three parts:

1. **[A key is declared once](#1-a-key-is-declared-once),** as a field with a
   type. Reading it, checking it and describing it come from that declaration.
2. **[A name is a reference to a declared item](#2-a-name-is-a-reference-to-a-declared-item),**
   resolved as the names in a schema are.
3. **[Editors ask one question](#3-editors-ask-one-question):** what can go here?

"The problem" and "Today" describe core before this was built. The Rust under
"Proposed" is the proposal's own, so names in core can differ.

## The problem

```idp title="config.idp"
publish_registries = {
    main = std::publish::MAINSTREAM_REGISTRY
}
```

This looks like Comline, but it isn't treated as Comline. `std::publish` is not a
module, `MAINSTREAM_REGISTRY` is not declared in any `.ids` file, and nothing
resolves the path. Core compares its text with a list in Rust
([core#436](https://github.com/ComlineProject/core/pull/436)), and before that it stored `none`
without an error.

Every key with a name in it has its own version of this:

| Written | How core reads it |
|---|---|
| `settings = acme::settings::Strict` | Splits the text into three and searches every schema of `acme` for a block of that name |
| `main = std::publish::MAINSTREAM_REGISTRY` | Compares the text with a list |
| `@validators = [MinChars(min = 3)]` in a schema | Resolves it through the schema's scope, with "not in scope" errors and fixes |

Only the last is a language feature. Types and constants in a schema work like
it. An annotation can't yet say that its value has to name a function, a field or
an enum variant (core#124).

## 1. A key is declared once

### Today

`specification_version` is one number, and three places in core know about it.

The reader, a `match` on the key's name:

```rust title="ir/interpreter/freezing.rs"
"specification_version" => {
    let Value::Number(version) = &node.value else {
        return Err("'specification_version' should be a number".into());
    };
    let edition = version.value.parse::<u8>().ok()
        .and_then(Edition::from_number)
        .ok_or_else(|| format!("'specification_version = {}' isn't an edition ...", version.value))?;
    vec![FrozenUnit::SpecificationVersion(edition.number())]
}
```

A table that describes the reader to editors, which tests compare with it:

```rust title="config/keys.rs"
let edition = ConfigKey::new(
    "specification_version",
    "The edition of the schema language this package is written in",
    format!("The edition of the schema language ... this core knows {}. ...", Edition::known()),
    ConfigShape::Integer { values: editions },
);
```

And `check_config` in `edition.rs`, which reads the key again to report the same
error with a position and a fix. The parser doesn't keep where a value is, so it
searches the text for the `=`.

### Proposed

The manifest is a struct, and a key is a field of it:

```rust
config! {
    /// What a package's `config.idp` says.
    pub struct Manifest {
        /// The edition of the schema language this package is written in.
        pub specification_version: Edition,

        /// Where this package can be published, by a name you choose.
        pub publish_registries: BTreeMap<String, Registry> = BTreeMap::new(),
    }
}
```

- **The field's name** is the key.
- **Its doc comment** is what an editor shows.
- **Its type** says what it accepts.
- **A default** makes it optional. `specification_version` has none, so leaving
  it out is an error.

A type says two things, what it accepts and how to read it:

```rust
impl ConfigValue for Edition {
    fn accepts() -> ValueType {
        ValueType::Integer { allowed: Edition::ALL.iter().map(|e| e.number()).collect() }
    }

    fn read(written: &Written, _: &Scope) -> Result<Self, Problem> {
        let known = |n| Edition::ALL.iter().copied().find(|e| e.number() == n);
        match written.value {
            Form::Integer(n) => known(n).map_or_else(
                || problem(written.span, format!("edition {n} isn't one this Comline knows")),
                Ok,
            ),
            _ => problem(written.span, "should be a number".into()),
        }
    }
}
```

That is all of `specification_version`. The other two places go away. Unknown
keys, missing keys and nested dictionaries are handled once, for every struct,
and `written.span` puts every error on the value it's about. Today most
`config.idp` errors have no position, and the editor shows them at the top of the
file.

Core reads `Manifest { specification_version: Edition::E1, .. }` from then on,
instead of searching a list of units for the one it wants.

`ValueType` is the type that annotations and settings keys already use
(`config_value.rs`). It gains lists, dictionaries of chosen names, and
references, and `ConfigShape` goes away. `schemas/config-idp.json` is written from
`Manifest::accepts()`.

## 2. A name is a reference to a declared item

### The item

`std` declares its registry in a schema, like anything else it has:

```ids title="std/src/publish.ids"
use std::config::Registry

/// Comline's official package registry.
const MAINSTREAM_REGISTRY: Registry = { uri = "https://registry.example" }
```

(The address is a placeholder: the official one isn't decided. Until it is, `std`
declares the registry as `{}`.)

`Registry` is a **config type**: a type for values that configure a package,
never sent on the wire. Core defines the config types, and they live in
`std::config`, so a schema with a `Registry` of its own keeps the name. Using one
as a field's type is an error.

### The reference

The key's type says which kind of item it takes:

```rust
pub enum Registry {
    /// `"https://..."` or `"local://..."`.
    At(String),
    /// A registry some package declares, by its path.
    Named(String),
}

impl ConfigValue for Registry {
    fn accepts() -> ValueType {
        ValueType::AnyOf(vec![
            ValueType::Address { schemes: &["https://", "local://"] },
            ValueType::Ref(ItemKind::Registry),
        ])
    }
    // `read` asks the scope: `scope.resolve(ItemKind::Registry, path)`
}
```

`Ref` resolves through the scope schemas use, so a wrong name gets the errors and
fixes that a wrong type name gets:

```text
config.idp:5:12: `acme::policy::Strict` isn't a registry
```

### What else this allows

An organisation can declare its registry once, and its packages name it:

```idp title="config.idp"
dependencies = { acme = { path = "../acme" } }
publish_registries = { internal = acme::publish::INTERNAL }
```

This isn't built yet: it's [step 7](#steps).

### In schemas

`Ref` is what core#124 needs for annotations. Their table stays as it is, and its
`value` column can now say what a name has to be:

| Annotation | Accepts |
|---|---|
| `@validators = [MinChars(min = 3)]` | a list of calls to a validator |
| `@phase = [Login, Play]` | a list of variants of the phases enum |
| `@reply = PlayClientbound.pong` | a function |

`@validators` stops being a special case, and the other two need no code of their
own to resolve, complete or rename.

## 3. Editors ask one question

### Today

| Where | What it has |
|---|---|
| The VS Code extension | A generated copy of core's table, and its own scanner to find which key the cursor is in |
| The language server | A scanner for `connections`, one for `code_generation`, and one more for registries (the first version of [language-server#223](https://github.com/ComlineProject/language-server/pull/223)) |

A new key works in an editor once someone writes the code for it there.

### Proposed

Core finds the key the cursor is in, once, in text that may not parse (`std:`
doesn't). It answers with what that key accepts, and suggestions follow from the
type:

```rust
match accepts {
    ValueType::Dict(keys) => keys.iter().map(|k| (k.name, k.docs)),
    ValueType::Integer { allowed } => /* each number */,
    ValueType::Address { schemes } => /* "https://", "local://" */,
    ValueType::Ref(kind) => scope.items(kind).map(|i| (i.path, i.docs)),
}
```

The program gives these suggestions, with no code for either key:

| Cursor | Suggested |
|---|---|
| At the root | `specification_version`, `publish_registries`, each with its doc comment |
| `specification_version = ` | `1` |
| `main = ` | `"https://"`, `"local://"`, `std::publish::MAINSTREAM_REGISTRY` with its doc comment |

Hover reads the same answer. Go-to-definition opens the item's declaration. The
extension's table and scanner go away, so every editor gets the same as VS Code.

## How an item is declared

Two forms could work. The typed constant is the one that was built.

**A typed constant (built).**

```ids
const MAINSTREAM_REGISTRY: Registry = { uri = "https://registry.example" }
```

**A keyword for each kind,** as `settings` is today.

```ids
registry MAINSTREAM_REGISTRY {
    uri = "https://registry.example"
}
```

| | Typed constant | Keyword per kind |
|---|---|---|
| A new kind of item | a config type in core | a config type, a keyword, grammar, formatter and highlighting |
| Grammar | one change: a constant's value can be `{ ... }` | one change per kind |
| New reserved words | none | one per kind, which a schema may already use as a name |
| Reads as | a constant with an unusual type | exactly what it is |

A keyword reads better. The constant was chosen because every kind after the
first is cheaper, and nothing that is a valid name today stops being one.
`settings` keeps its block: it exists, and its content is a tree and not a record.

## What has to be decided with it

- **Reading order.** A dependency's items can't be resolved before
  `dependencies` is read. So `specification_version`, `id` and `dependencies`
  take only literal values, and the other keys are read after them.
- **Without files,** as in the playground, only `std` items resolve. A name from
  a dependency says so, as `settings = acme::...` does today.
- **What is frozen doesn't change.** A package freezes the path of the registry
  it names (core#436), not the address. Moving a key to its struct moves no hash,
  and the golden hashes check that.
- **A package's own items do reach the IR,** since a dependant has to find them.
  That's an addition to the frozen format. `std`'s items don't need it, so they
  come first.

## Steps

Each step works without the next. Steps 1 to 5 are built.

1. **Values keep their position** in the `config.idp` parser, and `ValueType` gains
   lists, chosen names and references.
2. **`Manifest` for two keys,** `specification_version` and `publish_registries`,
   beside the current reader. No hash moves.
3. **`std/src/publish.ids`:** constants with a dictionary value, `std::config`, and
   `Ref` through the schemas' scope. The list from core#436 goes away.
4. **The other keys,** one pull request each. The `match` and `ConfigShape` go
   with the last.
5. **The question for editors** in core, then the language server on it, then the
   extension without its table.
6. **Annotations,** not built: `Ref` and lists in their table (core#124).
7. **A package's own items,** not built, with the IR format change.

## Not proposed

**Declaring the manifest itself in Comline,** as a `struct Manifest` in `std`.
Schema types describe data on the wire, where every value has a size and an
encoding. Config needs "an address or a name", names the user chooses, and
defaults. Adding those to schema types would put them in front of every generator,
for one file only core reads.

**A Rust list of names for each kind of item,** which is what core#436 did for
registries. It works for one name, with no docs page, no go-to-definition and no
way for a package to add its own.

## Open questions

1. Should `settings = acme::settings::Strict` become the block's real path, such as
   `acme::policy::Strict`? The `settings` in the middle is made up today. Changing
   it breaks packages that use it.
2. Should `comline.toml` be described the same way? The language server keeps a
   table of its keys too, and it's TOML, so only parts 1 and 3 would apply.
