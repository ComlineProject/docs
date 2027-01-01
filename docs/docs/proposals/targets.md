# Targets

Status: **accepted** · decided 2026-12-31, not built yet ·
[Several targets](#several-targets) decided 2027-01-01 · Discussed in
[docs#313](https://github.com/ComlineProject/docs/issues/313) · Extends
[Platforms](platforms.md)

**The question:** generated code can end up on a server, in a browser, or on a
chip with a few KB of memory, and not all of it works everywhere. How can
Comline tell before writing it?

Today you find out when you compile it for that machine. Instead, each side says
what it knows, and `comline` compares them:

| Who | Says | Where |
|---|---|---|
| The package's author | what the package promises to work with | `platforms` in `config.idp` |
| A target | what the machine has | a YAML file |
| A generator | what each feature needs | its own declaration |
| Whoever generates | where the code will run | `comline.toml` |

A **target** is what the generated code runs on: `thumbv6m-none-eabi`,
`node-22`, `browser`. The word means something else today, so
[some names change](#names-that-change).

## An example

A sensor sends readings to a gateway, and a dashboard in the browser reads them
back in large pages.

```idp title="config.idp"
code_generation = {
    languages = {
        rust#1.85.0 = {}
        c#11 = {}
        typescript#5.0 = {}
    }
}

platforms = {
    sensor  = { max_message = 1024 heap = false languages = [rust, c] }
    gateway = { max_message = 1048576 }
}
```

```ids title="weather.ids"
struct Reading {
    id: u32
    at: u64
    value: f32
}

struct Batch {
    station: char[max 32]
    readings: Reading[max 32]
}

struct Page {
    readings: Reading[max 4096]
}

@provider = Server
protocol Telemetry {
    function push(batch: Batch) -> bool;
}

@provider = Server
@platforms = [gateway]
protocol History {
    function read(from: u64) -> Page;
}
```

The sensor's own project then says where its code will run:

```toml title="comline.toml"
package = "../weather"

[[generate.output]]
language = "rust"
platform = "sensor"
target   = "thumbv6m-none-eabi"
side     = "client"
memory   = 4096
```

This one is refused, because that chip can't do atomic updates:

```text
error: `Telemetry` can't be generated for `thumbv6m-none-eabi`
  a connection needs atomic updates, and this target has none
  help: choose how to provide them with `portable-atomic`
```

The others only need a line or two:

| Consumer | Says |
|---|---|
| Sensor, in C | the same, with `language = "c"` and `target = "cortex-m0"` |
| Gateway, on Linux | `platform = "gateway"` |
| Dashboard | `target = "browser"` |

## What a package promises

Next to [`max_message`](platforms.md#declaring-platforms), a platform can say:

| Key | Promises |
|---|---|
| `heap = false` | it works without a heap |
| `floats = false` | no message has a floating-point number |
| `languages = [rust, c]` | which languages this is for. All the declared ones, if left out |

`languages` is there because TypeScript always needs a heap. Without it, the
package above couldn't be built, though nobody runs TypeScript on the sensor.

As with `max_message`, dropping one of these
[takes a reason](platforms.md#dropping-a-platform).

## Target files

A target is described in a YAML file:

```yaml title="targets/thumbv6m-none-eabi.yaml"
target: thumbv6m-none-eabi
language: rust
provides:
  pointer_width: 32
  byte_order: little
  atomics: load_store     # none, load_store or read_modify_write
  os: none
  rust:
    std: false
```

- **Each generator ships the files for its language.** If two generators are
  installed for one language, the one that runs uses its own.
- **Some facts are shared by every language,** and some belong to one, like
  Rust's `std`. The specification lists them all with their allowed values, and
  the files are checked against it.
- **A fact that's left out is unknown,** not "no". It's an error only when
  something needs it.
- **Memory isn't in here.** `thumbv6m-none-eabi` covers chips with 4 KB and with
  264 KB.

In CI, the files are compared with what `rustc`, the C compiler or the
interpreter says.

### Your own

For a board that isn't listed, write a file and name it by its path,
`target = "targets/my-board.yaml"`. It can start from a known target:

```yaml title="targets/my-board.yaml"
target: my-board
extends: thumbv6m-none-eabi
provides:
  atomics: read_modify_write   # through portable-atomic
```

It needs a name of its own, so a shipped target always means the same thing.
Since nobody else has checked your file, errors say which file a fact came from.

### What decides the facts

A file has to say enough for its facts to be certain, and what that takes depends
on the language. The specification lists it for each one:

| Language | What decides the facts | The file also says |
|---|---|---|
| Rust | the target's name | nothing |
| TypeScript | the browser or runtime | nothing |
| C | the compiler's flags | `compiler`, with the flags |
| Python and Lua, once they have a generator | the interpreter | `interpreter`, with its version |

A new language adds its own line, and its own facts under `provides`.

### C

`arm-none-eabi` has atomic updates with `-mcpu=cortex-m4` and none with
`-mcpu=cortex-m0`, so the name alone isn't enough:

```yaml title="targets/cortex-m0.yaml"
target: cortex-m0
language: c
compiler:
  clang: --target=arm-none-eabi -mcpu=cortex-m0
provides:
  pointer_width: 32
  atomics: load_store
  os: none
  c:
    hosted: false
    double_width: 64
```

### TypeScript

```yaml title="targets/browser.yaml"
target: browser
language: typescript
provides:
  typescript:
    ecmascript: 2022
    wasm: compile     # compile, import_only or none
```

`wasm` is there because the runtime compiles its core from WebAssembly.

A page can block that, even in a browser that supports it: a
`Content-Security-Policy` has to allow it with `'wasm-unsafe-eval'`. If yours
doesn't, write [your own](#your-own) file:

```yaml title="targets/strict-page.yaml"
target: strict-page
extends: browser
provides:
  typescript:
    wasm: none
```

#### The OS

`node-22` runs on several, so its file states no `os`, and nothing minds until
something needs one, such as the [transport](transports.md#where-a-transport-can-run)
`unix_stream@1`. Then it's an error, which suggests a file that states it:

```yaml title="targets/node-on-linux.yaml"
target: node-on-linux
extends: node-22
provides:
  os: linux
```

### Several targets

**Decided 2027-01-01:** `target` can be a list, since the same generated code can run
on more than one.

```toml title="comline.toml"
[[generate.output]]
language = "rust"
target   = ["x86_64-unknown-linux-gnu", "x86_64-pc-windows-msvc"]
```

Every one of them has to have what the code needs, and an error names the one that
doesn't. Only [transports](transports.md#where-a-transport-can-run) can differ from
one to another.

## What a feature needs

Generators already list the features they support, and from which language
version. Each entry can also say what it needs from the target. For Rust, once
its output builds without `std` (today everything needs it):

| Feature | Needs |
|---|---|
| structs with strings or lists | `heap` |
| connections | `heap`, and `atomics` of `read_modify_write` |
| `json@1`, `msgpack@1`, async | `std` |

- Only the features a package uses are compared.
- It can depend on the options. With `heap = false`, structs get fixed-size
  types and need no heap.
- `std` includes a heap, so `heap = false` with `json@1` is refused for Rust.
- Third-party generators say it the same way.
- A [transport](transports.md#where-a-transport-can-run) does too, in its profile.

## When it's compared

1. **At package build:** each platform's promises, for each of its languages.
2. **At generation:** the target and the device too. If no target is named,
   `comline` says that nothing was compared.
3. **When compiling:** generated code checks again. It checks what it needs, not
   the target's name, so a sensor's code still compiles for tests on a PC.

## Memory

`memory` is what a consumer can spare, in bytes. It's compared with what one side
holds: the largest message it sends and the largest it receives, plus the buffers
for both. What the application itself uses isn't counted.

`comline` only refuses when it's sure:

- **Rust:** when even the smallest layout is too big. The compiler does the exact
  check, on the declared targets only.
- **C:** the exact check, since the target decides the layout.
- **TypeScript:** no check.

Generated code has both sides in it, so `side = "client"` says which one runs
there. Without it, the smaller side is compared.

## Names that change

"Target" means several things today, so before 1.0
([cli#275](https://github.com/ComlineProject/cli/issues/275)):

| Today | Becomes |
|---|---|
| `comline targets` | `comline languages` |
| `--target rust` | `--language rust` |
| `[[generate.target]]` | `[[generate.output]]` |
| `target` in the [generator protocol](../reference/generator-protocol.md) | `language` |

`rust#1.85.0` is a **language version**. The old names fail with an error that
gives the new one. In the protocol, `target` then carries the facts of each target,
so a generator never has to open the files.

## Other options

| Option | Why not |
|---|---|
| Leave it to the compiler | it's found late, and only by whoever has that chip |
| Call it an environment | nothing to rename, but compilers already say "target" |
| Presets like `embedded` | a number can be checked, a label can't |
| `memory` in `config.idp` | it depends on the language and the chip |
| A stack limit | there's no reliable way to prove it yet |

## What has to exist first

- **Rust that builds without `std`**
  ([comline-rust#83](https://github.com/ComlineProject/comline-rust/issues/83)),
  and then without a heap
  ([comline-rust#242](https://github.com/ComlineProject/comline-rust/issues/242)).
- **[Platforms](platforms.md)** themselves
  ([core#373](https://github.com/ComlineProject/core/issues/373)).
- **A C generator,** for the C parts.
