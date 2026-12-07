# IDL / Schema

The **Interface Description Language** (IDL, also called __Schema__) is what you
write by hand. A schema file has the extension `.ids` and lives under a project's
`src/` directory. It defines the data shapes and the protocols that carry them,
independent of any language.

```ids title="greeting.ids"
const GREETING_MAX: u16 = 280

enum Language {
    English
    Spanish
    Japanese
}

/// A greeting in a given language.
struct Greeting {
    message: char[max GREETING_MAX]
    language: Language
    optional sender: char[max 64]
}

protocol Greeter {
    function greet(greeting: Greeting) -> bool;
}
```

## Declarations

A schema is a flat list of declarations, in any order:

| Keyword | Purpose |
|---|---|
| [`struct`](structure.md) | a data shape — named, typed [fields](structure.md#fields) |
| [`enum`](enum.md) | a closed set of named variants |
| [`protocol`](protocol.md) | a set of callable [`function`s](protocol.md) |
| [`error`](error.md) | a named failure with an interpolated `message` and fields, raised by functions with `!` |
| [`const`](const.md) | a compile-time constant: `const NAME: type = value` |
| [`type`](types.md#type-aliases) | a second name for a type: `type UserId = u64` |
| [`settings`](settings.md) | package/schema-wide authoring policy (`key = value`) — enforced at build time |
| [`validator`](validator.md) | a named, parameterised check on a field's value, run by generated code |
| [`use`](use.md) | pull declarations in from another schema or package |

## Annotations

A line `@key = value` above a declaration, field or function configures it:
`@validators`, `@envelope`, `@deprecated` and others. See
[Annotations](annotations.md).

## Comments and docs

`//` is a comment. `///` lines are [docstrings](docstrings.md) and attach to the
next declaration. `//!` lines at the top of a file are its
[module docs](docstrings.md#module-docs).

## Imports

```ids title="imports.ids"
use std::http::Request
use package::types::{User, Post}
use external::uuid::Uuid as UUID
use parent::common::*
```

A package's own schemas are reached only through `package::`, `parent::` and
`self::`, which resolve relative to the current schema; any other path means
`std` or a dependency. A type is then written with a name a `use` brought into
scope, as in Rust, or with a full path from `package`, `parent`, `self`, `std`
or a dependency's name. See [Imports](use.md).
