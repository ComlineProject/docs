# Trusting components

Status: **accepted** · decided 2026-12-26, [being built](#rollout) · builds on
[Components](components.md#trust) · answers part of
[cli#191](https://github.com/ComlineProject/cli/issues/191)

**The question.** Anyone can write a generator. Before Comline uses one, who has
to agree to it, to what exactly, and for how long? And how does that stay out of
the way of the people who build generators?

In short:

1. **What counts is who made the file:** Comline, you, or someone else.
2. **Someone else's is unsafe** until you trust it by hand, one component at a
   time, at a level you choose.
3. **Your own builds are linked once,** and then never asked about.

## What trust is about

A component runs in a sandbox, with no files, environment or network. Running one
can waste time, and little else.

**What it writes is the risk.** Generated code is compiled into your programs and
runs with all their rights. A documentation renderer has the same problem on a
smaller scale: its pages open in a browser.

So trusting a component means accepting the code it will write. The question
belongs where the component is first used, not where the file is downloaded.

## Today

- **Comline's own** (`comline/…`) are downloaded from Comline's repositories and
  checked against the hash in the release. Nobody is asked.
- **Someone else's** are asked about before the download, at their hash. The
  answer isn't recorded: once installed, a component is treated like any other.
- **A file is never asked about,** and its name is taken at its word. An archive
  that calls itself `comline/rust` becomes the default Rust generator.
- **A path in `comline.toml` is never asked about either.** It can name a native
  program inside the project, which isn't sandboxed. Running
  `comline generation` in a cloned project runs it.

## Decided

On 2026-12-26:

1. Components are split three ways: Comline's own, local builds, and someone
   else's.
2. Someone else's gets a strong prompt at its first use, and is refused where
   nobody can answer.
3. "Later versions" can be trusted, but only when they are signed.
4. Trust in a component holds for the whole machine. A path in `comline.toml` is
   trusted per project.
5. Adding a Git dependency takes one confirmation, with no levels.

## Three kinds

| | Example | What happens |
|---|---|---|
| **Comline's own** | `comline/rust` | no question |
| **Local build** | your generator, or your clone of someone's | linked once, then no question |
| **Someone else's** | downloaded, or a file you were sent | unsafe until you trust it |

### Comline's own

The name has to be proven, too:

- **With a signature by Comline's key,** however the file arrived. This waits on
  the key, [cli#146](https://github.com/ComlineProject/cli/issues/146).
- **Until then,** a download from Comline's own repositories counts. A file that
  claims a `comline/` name is treated as someone else's.

### Local builds

For writing a generator, or contributing to one:

```sh
comline component link ./target/wasm32-wasip1/release/go.wasm --name me/go
```

- **It trusts the place, not the hash,** so a rebuild is used without a question.
  Whatever can write to your build folder can already run programs as you.
- **It's always visible.** Every command that uses it says so, and
  `comline component list` marks it.
- **It takes the place of an installed component** with the same name, until
  `comline component unlink me/go`.
- **A fork gets its own name.** Linking as `comline/…` is refused, so a fork of
  `comline/rust` is `me/rust`, named in `comline.toml`.
- **A package proven with a local build can't be published,** since nobody else
  could get that generator.

A component's description is normally [saved when it's
installed](components.md#the-description-is-saved-at-install). For a link, the CLI
saves it again when the file has changed.

### Someone else's

These have levels:

| Level | What it allows | How it's given |
|---|---|---|
| **Unsafe** | install, list, read its description | the default |
| **Once** | one command uses it | at the prompt, or `--allow-unsafe acme/go` |
| **This version** | the file with this exact hash | at the prompt, or `comline component trust acme/go` |
| **Later versions** | also newer versions, signed with the same key | `comline component trust acme/go --later-versions` |

- **A new version starts as unsafe,** unless its component is trusted for later
  versions.
- **"Later versions" needs a signature.** A repository's address isn't enough:
  whoever takes over the account could release anything.
- **A different key, or none, takes trust away.** The CLI says what changed.
- **An older version isn't covered,** so nobody can be moved back to a release
  with a known problem.
- **`comline component untrust acme/go`** takes back every level at once.

**A team's own generator** fits here: signed with the team's key, and trusted once
for later versions on each machine.

## The prompt

The first command that needs an unsafe component shows what is known, and asks for
its name. A `y` is too easy to give without reading:

```text
$ comline generation
warning: `acme/go` 1.2.0 is unsafe. Comline has not checked it, and it
writes code that will run in your programs.

  from       https://github.com/acme/comline-go
  hash       blake3:9f2c…
  signed     no
  generates  go 1.21 or later
  trusted before: 1.1.0

Type `acme/go` to trust exactly this version, `once` to use it this one time,
or press Enter to stop:
```

- **One component at a time.** There's no "all", and no pattern like `acme/*`: two
  components from the same owner have nothing in common but the owner.
- **The same name from another repository** is another component, and starts as
  unsafe.
- **Without a terminal,** as in CI, the command stops with exit code `2` and
  prints the line to run. `comline component trust acme/go --hash blake3:…` names
  the exact file in place of the typed name.
- **In the editor,** a message says that a named generator isn't trusted yet, with
  the command. There's no button: opening a project shouldn't lead to a one-click
  yes.

### What is known isn't who is trusted

The CLI shows its evidence, and the person decides. More evidence never raises a
level by itself: a signature says who made a file, not whether it's good.

| Evidence | What it shows |
|---|---|
| None: a file | nothing |
| Downloaded from a repository | whoever controls it published this file |
| Signed | the holder of this key made it, wherever it was downloaded |
| Attested | that repository's own workflow built it, from this commit |

Signatures are [minisign's](offline/supply.md#tooling-into-the-gap), as for
Comline's own releases, and can be checked offline. Checking an attestation needs
much more code, so the CLI only points to it at first.

## Paths in `comline.toml`

`generator = "<path>"`, and `renderer` under `[doc]`, let the project choose what
runs. The program may be native, and may change at any time. So the project is what
gets trusted:

- **The first use asks,** naming the project, the path, and whether the program is
  sandboxed.
- **The answer holds for that path in that project.** Another path asks again. A
  rebuilt program doesn't.
- **Without a terminal,** `--allow-unsafe <path>` allows it for one command.

This is one yes or no, without levels. Trusting a path trusts whoever can change
that project, as running its build scripts would.

## Git dependencies

They bring schemas and don't run anything, so there are no levels:

- **A path dependency** is yours, and isn't asked about.
- **`comline deps add --git`** shows the repository, the commit, and any Git
  dependencies it brings along, and asks once. Without a terminal, a flag says yes.
- **After that, its pin protects it.** The commit and the content hash are in
  `config.idp`, and other content stops the build.

A project you clone has already accepted its dependencies, so building it doesn't
ask.

## Where trust is kept

**In the user's configuration on that machine,** in a file of its own. For a
component, it holds the name, the repository, the level, and the hash or the key.
For a path, it holds the project's directory and the path.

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

## Alternatives

| | Asked | Weakness |
|---|---|---|
| At install, not recorded (today) | once per download | installing and using are the same decision, and files and paths aren't asked about |
| Only a warning | never | a warning in a build log is rarely read |
| Refuse everything that isn't Comline's own | never | punishes the people who build generators |
| Trust a repository or an owner | once per owner | trust in one component spreads to all of them |
| Trust exact hashes only | at every version | people stop reading what they accept |
| **By who made it, with levels (chosen)** | at first use, then as the level says | more to explain |

## What this leaves out

- **Limits on what generated code may contain,** which stays in cli#191.
- **Reviews and warnings about bad versions,** which need the registry. They
  would be more evidence, not a level.

## Rollout

1. **Paths in `comline.toml`:** the record of what is trusted, and the question per
   project. First, because it's the only case that runs outside the sandbox.
   *Built in [cli#244](https://github.com/ComlineProject/cli/pull/244).*
2. **Unsafe, once, and this version,** with the prompt. A file that claims a
   `comline/` name becomes unsafe, and so does everything already installed that
   isn't Comline's own.
   *Built in [cli#245](https://github.com/ComlineProject/cli/pull/245).*
3. **`comline component link`.** Released together with step 2, so that nobody
   building a generator is asked at every rebuild.
   *Built in the same pull request, on
   [generation#238](https://github.com/ComlineProject/generation/pull/238).*
4. **Git dependencies,** and the editor's message.
   *Built in [cli#246](https://github.com/ComlineProject/cli/pull/246) and
   [language-server#197](https://github.com/ComlineProject/language-server/pull/197).*
5. **Signatures,** then "later versions" and Comline's own key.
6. **The organisation's list.**

Steps 1 to 3 come before
[generators are named in `config.idp`](components.md#rollout), since packages will
then start naming other people's.
