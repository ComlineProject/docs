# Recipes

The [Guides](../guides/index.md) explain how Comline works, and the
[Language Guides](../languages/index.md) cover each runtime's API. Recipes
start from a situation instead: *I'm doing X, in Y, how do I make Comline fit?*

Each recipe is short and practical. It links into the guides and reference
for the why, rather than repeating them.

## Recipes are provisional

This section is a staging area, not a permanent home. A recipe ends in one of
two ways:

- **Promoted.** The pattern is stable, or Comline grows first-class support for
  it, so the content moves into a Guide or Language Guide and the recipe is
  removed.
- **Retired.** The workaround it describes is no longer needed, so it is
  deleted.

Every recipe says which Comline version it was last verified against. If that
is several releases behind, treat it with suspicion.

## Sections

| Section | Start here when | Examples |
| --- | --- | --- |
| [Environments](environments/index.md) | the question is *where the code runs* | the browser through WASM, `no_std` targets, containers, serverless |
| [Integrations](integrations/index.md) | the question is *which app or framework it lives inside* | Tauri, Axum, Bevy, Node / Deno / Bun |
| [Patterns](patterns/index.md) | the question is *a situation*, whatever the environment | sharing a connection, testing with the in-memory transport, rolling out a schema change |

When a recipe spans more than one of these, file it under the angle a reader
would search by first.

## Writing a recipe

Copy this template into the right section and add it to the `nav` in
`mkdocs.yml`:

```markdown
# <Short title: what the reader is doing>

!!! info "Last verified"
    Comline <version>, <YYYY-MM-DD>

## Situation

One or two sentences on the problem.

## Applies to

Languages, generator and runtime versions, envelope or format if it matters.

## Recipe

The steps and the code.

## Why it works

Link into the Guides or Reference instead of re-explaining.

## Caveats

What breaks it, what it doesn't cover, and what would make it obsolete.
```
