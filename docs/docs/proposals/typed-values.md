# Values of any type

Status: **under discussion** · Raised while making config values real items
([docs#305](https://github.com/ComlineProject/docs/pull/305)) · Includes
[core#393](https://github.com/ComlineProject/core/issues/393) · Shares its values with
[core#124](https://github.com/ComlineProject/core/issues/124)

**The question:** should a schema be able to write a value of any type (an enum's
variant, a struct, a list) wherever a value of that type is expected?

**Recommended: yes, in four steps,** each useful without the next:

1. **[A field's default reaches generated code](#1-a-default-reaches-generated-code).**
   Today it does nothing there.
2. **[An enum's variant is a value](#2-an-enums-variant-is-a-value):**
   `language: Language = Language::English`.
3. **[A struct and a list are values](#3-a-struct-and-a-list-are-values):**
   `const LOBBY: World = { id = 1, name = "lobby" }`.
4. **[A constant is named from annotations and `config.idp`](#4-a-constant-is-named-from-annotations-and-configidp).**

Step 1 is worth doing whatever is decided about the others. Step 2 builds on
[What an enum is](https://github.com/ComlineProject/docs/pull/307).
Refusing a default of the wrong type needs neither, and can be done now.

The Rust and TypeScript under "Generated" were written by hand, then compiled and
run. None of this is built, and generated names are open to change.

## Today

A [constant](../guides/idl/const.md) is a primitive: an integer, a boolean or a
string. A [field's default](../guides/idl/structure.md#fields) can be the same, or
the bare word `default`. With other types, this is what `comline package check`
and the generators do:

| Written | Checked | In generated code |
|---|---|---|
| `width: u32 = 800` | yes | nothing: `pub width: u32` |
| `language: Language = default` | nothing to check | nothing |
| `language: Language = Language::English` | no, it passes | nothing |
| `language: Language = 7` | no, it passes | nothing |
| `const FALLBACK: Language = Language::English` | refused: only primitives | |
| `const LOBBY: World = { id = 1 }` | refused: a syntax error | |
| `tags: u8[max 3] = [1, 2]` | refused: a syntax error | |

Two problems come before any new feature: a default is written and then ignored,
and a default of the wrong type passes
([core#393](https://github.com/ComlineProject/core/issues/393)).

## 1. A default reaches generated code

```ids
struct Window {
    width: u32 = 800
    height: u32 = 600
    title: char[max 32] = "lobby"
}
```

A default is what a new value starts with. **It is not sent, and a decoder never
fills it in:** a missing required field stays an error. That is already how
versions are compared, where changing a default is a patch
([Schema compatibility](schema-compatibility.md)).

=== "Rust"

    ```rust
    impl Default for Window {
        fn default() -> Self {
            Self { width: 800, height: 600, title: "lobby".to_string() }
        }
    }

    // In your code:
    let window = Window { width: 1024, ..Default::default() };
    ```

=== "TypeScript"

    ```ts
    export const windowDefaults = {
        width: 800, height: 600, title: "lobby",
    } satisfies Partial<Window>;

    // In your code:
    const window: Window = { ...windowDefaults, width: 1024 };
    ```

In Rust, `Default` needs a value for every field, so it is generated only when each
field has a default or is `optional`. TypeScript can hold just the ones there are.
What Rust gets for the rest is [open](#open).

## 2. An enum's variant is a value

```ids
enum Language {
    Dutch
    English
}

const FALLBACK: Language = Language::English

struct Message {
    language: Language = Language::English
    reply_in: Language = FALLBACK
}
```

- **It's written `Language::English`,** as a path, like every other name another
  declaration owns. An enum from another schema is written as its type is:
  `types::Language::English`.
- **A bare `English` is refused,** with the full path as the fix. On its own it
  looks like a constant called `English`.
- **A wrong name is an error** that suggests the closest variant, and so is a value
  of another type. That closes core#393 for enums.

=== "Rust"

    ```rust
    pub const FALLBACK: Language = Language::English;
    ```

=== "TypeScript"

    ```ts
    export const FALLBACK: Language = Language.English;
    ```

**A variant isn't an integer,** even where a language makes it one. The constant has
whatever type the enum has in that language: in C, `#define FALLBACK LANGUAGE_ENGLISH`.
A `u8` constant or a size can't be `Language::English`.
[What an enum is](https://github.com/ComlineProject/docs/pull/307) says why, and
where a variant's number comes from.

**The frozen format likely stays as it is.** It already keeps a name written as a
value by its path, which is how `Language::English` is stored now.

## 3. A struct and a list are values

```ids
struct World {
    id: u8
    name: char[max 32]
    tags: Tag[max 4]
    optional motd: char[max 128]
}

type Tag = char[max 16]

/// Where everyone starts.
const LOBBY: World = {
    id = 1,
    name = "lobby",
    tags = ["safe"]
}

struct Join {
    world: World = LOBBY
}
```

- **The type comes from the place** the value is written, so it isn't repeated. A
  struct inside another is written the same way.
- **Each key is checked as that field's default is:** its type, its range and its
  maximum size.
- **A key can be left out** when its field is `optional` or has a default. Any
  other missing key is an error, and so is one the struct doesn't have.
- **A list** has to fit its type's length.
- **Unions wait** for [tagged unions](tagged-unions/index.md), which decide how a
  member is named.

=== "Rust"

    ```rust
    /// Where everyone starts.
    pub static LOBBY: LazyLock<World> = LazyLock::new(|| World {
        id: 1,
        name: "lobby".to_string(),
        tags: vec!["safe".to_string()],
        motd: None,
    });

    // In your code:
    println!("{}", LOBBY.name);
    let world: World = LOBBY.clone();
    ```

=== "TypeScript"

    ```ts
    /** Where everyone starts. */
    export const LOBBY: Readonly<World> = { id: 1, name: "lobby", tags: ["safe"] };
    ```

Rust can't build a filled `String` or `Vec` in a `const`, so the value is made on
first use. A struct with no text or list in it is a plain `const`:

```rust
pub const SMALL: Size = Size { width: 320, height: 240 };
```

A constant changes from one to the other only when its struct gains its first text
or list, which its users notice anyway: the struct has a new field.

**The frozen format grows.** A value can now be a struct or a list, which an older
Comline can't read, so this needs a new format version. Packages that use neither
should keep their hashes, and the golden hashes in core have to prove it.

## 4. A constant is named from annotations and `config.idp`

### In `config.idp`

`std` already declares its registry this way in a draft
([core#438](https://github.com/ComlineProject/core/pull/438)). There, `{ ... }` is accepted in
`std` alone:

```ids title="std/src/publish.ids"
const MAINSTREAM_REGISTRY: Registry = {}
```

With step 3 that stops being an exception. The line stays the same, and any package
can write its own:

```ids title="acme/src/publish.ids"
use std::config::Registry

/// Where acme's packages go.
const INTERNAL: Registry = { uri = "https://packages.acme.example" }
```

```idp title="another package's config.idp"
dependencies = { acme = { path = "../acme" } }
publish_registries = { internal = acme::publish::INTERNAL }
```

An organisation then writes its address once. A constant that only configures
packages has nothing to generate, so generators skip it.

### In annotations

An annotation whose value is a dictionary could take a constant instead, so that a
repeated value gets a name. `@retry` is made up, to show the shape:

```ids
const PATIENT: RetryPolicy = { attempts = 5, delay_ms = 200 }

@retry = PATIENT
function fetch(id: u64) -> Page;
```

This is the reference that [core#124](https://github.com/ComlineProject/core/issues/124) proposes
for annotations, with one more kind of thing to refer to. The two should share how
values are parsed, checked and frozen.

## Who it's for

| Use | Step | How useful |
|---|---|---|
| Starting a value from the schema's defaults | 1 | high: people write them now and get nothing |
| Picking an enum's default | 2 | high: only the first variant can be asked for with `default` |
| One registry for an organisation's packages | 4 | high for organisations, low for one package |
| A struct as a default | 3 | medium |
| Reusing an annotation's value | 4 | medium: [settings](../guides/idl/settings.md) may cover part of it ([core#125](https://github.com/ComlineProject/core/issues/125)) |
| Known values shared by both sides, such as a starting world | 3 | low to medium |

Elsewhere, Cap'n Proto and Thrift have struct constants, and Protobuf doesn't.

## What it costs

| Step | Core | Frozen format | Generators |
|---|---|---|---|
| 1 | nothing | the same | each language writes defaults |
| 2 | checks a variant | likely the same | each language writes a variant |
| 3 | grammar for lists, and checks for structs and lists | **a new version** | each language writes nested values |
| 4 | finds a constant in a dependency | nothing more | skip constants for `config.idp` |

**Comparing versions needs no new rule.** A constant's value already counts by what
it reaches: a validator makes it major, only a field's default a patch, and
nothing on the wire minor.

## Alternatives

- **A keyword for each kind of item** (`registry MAINSTREAM_REGISTRY { ... }`).
  Clear for a registry, but each new kind needs its own grammar, and it does
  nothing for defaults or enums.
- **Written as a call** (`World(id = 1, name = "lobby")`), like a validator's
  arguments. It says the type, which the place already says, and `config.idp`
  writes the same value with `{ ... }`.
- **Steps 1 and 2 only.** Covers the most common uses with no format change.
  `std`'s registry stays an exception, and packages can't declare one.

## Open

- **A Rust struct where only some fields have a default.** Nothing, or a function
  that takes the others: `Window::with_defaults(title)`. Recommended: start with
  nothing, and add the function if people ask.
- **`= default` for a struct.** Recommended: the same as `{}`, so an error if one of
  its fields has no default. It passes unchecked today.
- **`= default` for an enum** is its first variant, so reordering the enum changes
  the default, and nothing reports that today. Step 1 makes it matter.
  [What an enum is](https://github.com/ComlineProject/docs/pull/307) proposes reporting it as a
  changed default.
- **Validators on a written value.** They run in generated code, not in the
  compiler. A constant that breaks its own struct's validator would only be found
  when it's sent. Recommended: say so in the guide, and check it at build time
  later.
- **Variants in annotations.** core#124 writes them bare, `@phase = [Login, Play]`,
  because the annotation names the enum. Recommended: allow both there, and only
  the path in a value.
- **Fractions.** The grammar has no `0.5`, so a float can only be given a whole
  number. Struct values make that more noticeable. It can be added on its own.
- **Whether `std::config` types can be fields.** A draft refuses them, since they
  are never sent. Recommended: keep refusing.
