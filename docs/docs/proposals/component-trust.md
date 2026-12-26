# Trusting components

Status: **draft** · builds on [Components](components.md#trust) · answers part of
[cli#191](https://github.com/ComlineProject/cli/issues/191)

**The question.** Anyone can release a generator from a git repository. Before
Comline uses one, who has to agree to it, to what exactly, and for how long?

In short:

1. **A component that isn't Comline's own is unsafe** until someone trusts it by
   hand. It can be installed and looked at, but not used.
2. **Trust is given to one component,** never to a repository's owner, a host or
   a list.
3. **There are levels:** one use, one exact version, or later versions signed
   with the same key.

## What trust is about

A generator runs in a sandbox, with no files, environment or network. Running one
can waste time, and little else.

**What it writes is the risk.** Generated code is compiled into the user's
programs and runs with all their rights. A documentation renderer has the same
problem on a smaller scale: its pages open in a browser.

So trusting a component means accepting the code it will write. The question
belongs where its output is first used, not where the file is downloaded.

## Today

- **Comline's own** (`comline/…`) are downloaded from Comline's repositories and
  checked against the hash in the release. Nobody is asked.
- **Anyone else's** are asked about before the download, at their hash. The
  answer isn't recorded: once installed, a component is treated like any other.
- **From a file, nobody is asked.** The file's name is taken at its word, so an
  archive that calls itself `comline/rust` becomes the default Rust generator.
- **Releases have GitHub attestations,** which the CLI doesn't check.

## The levels

| Level | What it allows | How it's given |
|---|---|---|
| **Unsafe** | install, list, read its description | the default |
| **Once** | one command uses it | `--allow-unsafe acme/go` on that command |
| **This version** | the file with this exact hash | `comline component trust acme/go` |
| **Later versions** | also newer versions, signed with the same key | `comline component trust acme/go --later-versions` |
| **Comline's own** | everything, with no question | a signature by Comline's key |

- **A new version starts as unsafe,** unless its component is trusted for later
  versions.
- **"Later versions" needs a signature.** A repository's address isn't enough:
  whoever takes over the account could release anything. An unsigned component is
  trusted one version at a time.
- **A different key, or none, takes trust away.** A component trusted for later
  versions whose next release isn't signed with that key is unsafe again, and the
  CLI says what changed.
- **An older version isn't covered** by "later versions", so nobody can be moved
  back to a release with a known problem.
- **`comline component untrust acme/go`** takes back every level at once.

An unsafe component is refused with the command to run, and exit code `2`:

```text
$ comline generation
error: `acme/go` 1.2.0 is unsafe: nobody has trusted it on this machine
  look at it and decide: `comline component trust acme/go`
```

## Giving trust

`comline component trust` shows what is known, and asks for the component's name.
A `y` is too easy to give without reading:

```text
$ comline component trust acme/go
acme/go 1.2.0
  from       https://github.com/acme/comline-go
  hash       blake3:9f2c…
  signed     no
  generates  go 1.21 or later
  trusted before: 1.1.0

It writes code that will run in your programs. Comline has not checked it.
Type `acme/go` to trust exactly this version:
```

- **One component per command.** There's no `--all`, and no pattern like
  `acme/*`: two components from the same owner have nothing in common but the
  owner.
- **The same name from another repository** is another component, and starts as
  unsafe.
- **Without a terminal,** as in CI, `--hash blake3:…` names the exact file in
  place of the typed name. "Later versions" can't be given that way.

### What is known isn't who is trusted

The CLI shows its evidence, and the person decides. More evidence never raises a
level by itself, since a signature says who made a file, not whether it's good.

| Evidence | What it shows |
|---|---|
| None: a file | nothing |
| Downloaded from a repository | whoever controls it published this file |
| Signed | the holder of this key made it, wherever it was downloaded |
| Attested | that repository's own workflow built it, from this commit |

Signatures are [minisign's](offline/supply.md#tooling-into-the-gap), as for
Comline's own releases, and can be checked offline. Checking an attestation needs
much more code, so the CLI would only point to it at first.

## Where trust is kept

**In the user's configuration on that machine,** in a file of its own. For each
component, it holds the name, the repository, the level, and the hash or the key.

- **Not in the project.** A `comline.toml` that names `acme/go` asks for it. If it
  could also trust it, cloning a repository would be enough to be attacked.
- **Not in the component store.** Whatever can put a file there would then also
  decide that it's trusted.
- **Not from a dependency or a published package.** The generator that
  `config.idp` says a package was
  [proven with](components.md#proven-with-and-generated-with) is a fact about the
  package. Each consumer still decides whether to run it.

**An organisation can provide its own list,** read-only and beside the
[components it provisions](components.md#the-store). It can also forbid trusting
anything that isn't on the list.

## Comline's own

The name `comline/…` has to be proven too:

- **With a signature by Comline's key,** however the file arrived. This waits on
  the key, [cli#146](https://github.com/ComlineProject/cli/issues/146).
- **Until then,** a download from Comline's own repositories counts. A file that
  claims a `comline/` name is unsafe, and is trusted by hand like any other.

The second rule can be built now, and closes the gap described under
[Today](#today).

## In the editor

The language server never runs a generator, so nothing there is unsafe. It shows
that a named generator isn't trusted yet, with the command. It has no button to
trust one: opening a project shouldn't lead to a one-click yes.

## Alternatives

| | Asked | Weakness |
|---|---|---|
| At install, not recorded (today) | once per download | installing and using are the same decision, and files aren't asked about |
| Trust a repository or an owner | once per owner | trust in one component spreads to all of them |
| Trust exact hashes only | at every version | people stop reading what they accept |
| **Levels, per component (proposed)** | at first use, then as the level says | more to explain |

## What this leaves out

- **Native generators,** given by a path in `comline.toml`, aren't sandboxed and
  aren't components.
- **Limits on what generated code may contain,** which stays in cli#191.
- **Reviews and warnings about bad versions,** which need the registry. They
  would be more evidence, not a level.

## Rollout

1. **The record and the two basic levels:** unsafe, and trusted at this version.
   A file claiming a `comline/` name becomes unsafe. Components that are already
   installed and aren't Comline's own become unsafe once.
2. **`--allow-unsafe`,** and the editor's message.
3. **Signatures,** then "later versions" and Comline's own key.
4. **The organisation's list.**

Step 1 should come before
[generators are named in `config.idp`](components.md#rollout), since packages will
then start naming other people's.

## Open questions

1. **Is an unsafe component refused, or used with a warning?** Proposed: refused.
   A warning in a build log is rarely read.
2. **Is "later versions" wanted at all?** Proposed: yes, but only with a signature.
   Without it, every update is a new decision.
3. **Should trust be limited to one project?** Proposed: not at first. It would be
   safer, but the same generator would be asked about in every project.
4. **Should Git dependencies be trusted the same way?** They bring schemas, not
   programs, so this page leaves them alone.
