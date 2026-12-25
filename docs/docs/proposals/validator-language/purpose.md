# What a validator is for

Status: **draft** · The first decision for
[what a validator can say](index.md); the proposals depend on it

**The question:** when a schema puts `@validators = [MinChars(min = 3)]` on a
field, what does it promise, and to whom?

## Two readings

| | A contract | A local convenience |
|---|---|---|
| What it promises | every value a receiver accepts passed this check, whichever language sent it | the side that runs it checks its own values; the schema records the intent |
| Who relies on it | the receiver's code, which can skip checking again | nobody beyond the side that ran it |
| Same meaning in every language | **required,** proven by conformance tests | best effort |
| A change to it | a change to what peers accept | a change to documentation and local behaviour |
| Prior art | Smithy constraint traits (a server must reject what fails them); protovalidate's standard rules | JSON Schema's `format`, which became annotation-only by default in draft 2019-09 because implementations disagreed on what passed |

## Where Comline already stands

Comline already treats validators partly as a contract and partly not:

- **Like a contract:**
  - compatibility reports a narrowed validator set as **major**, under its own
    "validation tightened" category;
  - `validate_on_decode` makes a provider refuse a call whose arguments
    fail;
  - core#96 settled that `length` must count the same way in every language,
    so the same schema accepts the same strings.
- **Like a convenience:**
  - the shape hash leaves validators out, so the handshake can't tell that two
    peers check differently;
  - checks don't run on decode unless the consumer turns them on;
  - TypeScript doesn't run them yet.

## Leaning: a contract

- **That is what users already read into them.** A field that says
  `MinChars(min = 3)` reads as "this is never shorter than 3". If a Rust
  sender and a TypeScript receiver disagree about what passes, the schema has
  told someone something false.
- **Compatibility already treats them as one.** Reporting a tightened check
  as major only makes sense if peers rely on it.
- **The JSON Schema story is the warning.** Checks with no exact meaning
  became, in practice, checks nobody could rely on, and were demoted to
  annotations.

What a contract requires of the proposals:

1. **Exact meaning per check,** written in the spec, with conformance vectors
   (values that must pass, values that must fail) run against every
   generator.
2. **A way to mark what can't meet that bar,** which is what
   [native validators](native.md) are.
3. **A decision about the handshake** (below).

## The handshake, if a contract

A differing validator set doesn't stop a peer decoding a value, which is why
it's out of the shape hash. Three options:

| Option | Effect |
|---|---|
| **Leave it out** (today) | peers that check differently connect silently; compatibility reports catch it at build time, not at connect time |
| **A separate handshake fact,** a hash of the effective validators per function | a mismatch is visible and reported, but doesn't refuse the connection; a provider's policy can refuse it |
| **Into the shape hash** | a mismatch refuses the connection, as a type change does; strict, and changing a message would refuse connections too unless messages are left out |

**Leaning: a separate fact,** with a policy that chooses what a mismatch
does, `validators_differ = warn | refuse`, defaulting to `warn`. That is the
shape [`comline.handshake@2`](../../reference/wire/handshakes/comline.handshake@2.md#parameters)
already uses for `same_version_differs`.

## If a convenience instead

- [Proposal B (CEL)](cel.md) and [Proposal C](own-language.md) become
  cheaper: small differences between languages are acceptable.
- Compatibility should stop reporting tightened validators as major, or
  report them as advisory.
- The guide should say plainly that a validator isn't a guarantee across
  languages.
