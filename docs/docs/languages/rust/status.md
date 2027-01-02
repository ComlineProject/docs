# Status

## Feature support

| Language | Generator | Modes | Runtime |
| --- | --- | --- | --- |
| [Rust](index.md) | shipped | `code`, `lib` | `comline-runtime`, `no_std`-first; sync, or async with `async = true` |
| [TypeScript](../typescript/index.md) | shipped | `code`, `lib` | `@comline/runtime`, async/Promise-based |
| [C](../c/index.md) | none yet | — | `comline-runtime-ffi`, the protocol core through its [C ABI](../../reference/languages/c-abi.md) |
| Python, Lua, Luau | none yet | — | — |

## What each runtime speaks

The existing runtimes speak the supported [built-in envelopes](../../reference/wire/envelopes/index.md),
the supported [data formats](../../reference/wire/formats/index.md) and are
byte-compatible with each other.

The full matrix, proven against the conformance corpus, is in
the [language reference](../../reference/languages/index.md#runtimes-side-by-side).
