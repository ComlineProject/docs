# Native validators

Status: **draft** · Combines with any of the proposals; see the
[section overview](index.md)

**The idea:** a schema can declare a check by name, with its targets,
parameters and documentation, but no body. Each language supplies the code.
The schema states the contract; the code that keeps it lives outside the
schema.

## Shape

```ids
/// Checks a card number's Luhn check digit.
validator Luhn for string native

/// Checks a date exists: February 30th fails, February 29th passes in a
/// leap year.
validator ValidDate for std::time::Date native
```

Used like any other validator:

```ids
struct Payment {
    @validators = [Luhn]
    card_number: char[max 19]
}
```

## In generated code

The generator emits a hook that the package must implement. A missing
implementation fails as early as the language allows.

- **Rust:** a trait in the generated crate. The generated `validate()` calls
  it, so a missing implementation is a compile error.

  ```rust
  impl comline_generated::validators::Luhn for MyValidators {
      fn check(value: &str) -> bool { /* … */ }
  }
  ```

- **TypeScript:** an interface the package passes when it creates its
  client or provider. A missing one is a type error, or a startup error in
  plain JavaScript.

## What it buys

- **Anything is possible.** Cross-field checks, check digits, lookups in a
  table that ships with the code.
- **The rest stays simple.** [Proposal A's](closed-set.md) catalog doesn't
  need to grow to cover rare needs.
- **The schema still documents it.** Readers, docs and the editor see the
  name, targets and docstring.

## What it costs

- **No guarantee it means the same thing everywhere.** Two languages'
  implementations can disagree. Under a [contract](purpose.md), a native
  validator is the one place where a schema says "trust each side's code".
  It should be visibly marked: in docs, in the editor, and in compatibility
  reports.
- **Every language's users write it again.** A Rust provider and a TypeScript
  client of the same schema each implement `Luhn`.
- **Compatibility is blind to it.** Only adding, removing or changing its
  parameters is visible. A change to its code isn't.

## Open

- **Sharing an implementation.** Could a dependency package ship native
  implementations alongside its schemas, so `Luhn` is written once per
  language, not once per user?
- **std's own natives.** Checks std defines with native code in each
  first-party runtime (`ValidDate`), as opposed to ones users write.
- **The marker:** whether a native validator must be acknowledged where it's
  used, as a [given-up guarantee](../guarantee-marker/index.md) is.
