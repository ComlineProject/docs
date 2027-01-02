# The registry

Status: **under discussion** · the main points [agreed](#agreed-so-far)
2026-12-31, nothing built, [hosting and schema packages](#open-questions) still open ·
builds on [Components](components.md),
[Trusting components](component-trust.md) and
[Offline and air-gapped use](offline/index.md) · for
[1.0](../conduct/readiness.md)

**The question.** Where do published generators and schema packages live, who owns
their names, and how does something get published, so that people can find and use
them, mirrors and companies can run their own, and nothing is trusted just for being
there?

In short:

1. **Reading is plain files:** an index and archives, which any web host can serve.
   Only publishing needs a server, except to a directory.
2. **People have a Comline identity.** Accounts at GitHub, GitLab and others are
   linked to it. None of them is the identity.
3. **A repository's CI publishes,** without a stored password.
4. **Being published isn't being trusted.**

## Agreed so far

On 2026-12-26:

- The identity is Comline's own, and ties to other services. A registry that only
  knows one service's accounts depends on that service.
- Publishing is from CI first. By hand, with a signing key, can come later.
- Companies can run their own registry, from the start.

On 2026-12-27:

- Names are first come, first served, except that a known name needs
  [a proven link](#owners).
- Publishing ends up in `comline`, with some of its code in
  [a crate of its own](#where-the-code-lives), a new `comline-registry`.
- The registry [keeps the source code](#what-a-copy-holds) that generators are built
  from, beside the built generators.
- Files come from [more than one place](#more-than-one-source). How many counts towards a
  score, and the official registry requires a minimum of three, for everything in it.

On 2026-12-31:

- Availability and origin are [two scores](#two-scores-not-one), and neither changes a
  trust level.
- A published package [includes its `.ids` files](#what-a-copy-holds).
- Comline's maintainer decides disputes over names, and removals, until there's a team.

On 2027-01-01:

- [Nothing private is published](#nothing-private-is-published), such as the user name of
  whoever built a package.
- Generators are named [by the same rule as packages](#one-rule-for-names), with `_` and
  no `-`.
- A directory and a `private` registry are stored and published
  [by name only](#nothing-private-is-published).
- A package's owner comes [from publishing](#what-a-package-is-called), and isn't in its
  `config.idp`.
- A registry can be [a directory](#a-registry-in-a-directory), which is published to by
  hand from the start. Air-gapped networks need that for their own packages.

Decided earlier:

- It ships at 1.0.
- [A hash is the identity, and the location can
  change](offline/supply.md#identity-is-the-hash-location-is-replaceable).
- Every generator version that a published package names
  [stays available](components.md#what-the-promise-also-depends-on).
- The registry can run newer generators over published packages, and
  [record that they work](components.md#proven-with-and-generated-with).

## What exists

A [server](https://github.com/ComlineProject/package-registry) stub, on hold, with
sign-in through GitHub and GitLab begun, and an unfinished
[website](https://github.com/ComlineProject/package-registry-frontend). `config.idp`
has `publish_registries`, and core rejects a registry dependency. Generators are
released on GitHub, each with a [manifest](components.md#what-a-component-is).

## Two kinds, one registry

A generator and a schema package need the same things: a name, versions that never
change, a hash, a signature and an owner. So they share one registry, one index format
and one way to publish. Each entry says its kind, and a name belongs to one kind.

**Generators come first.** Their releases already have a manifest that says
everything an index needs.

### One rule for names

A `congregation` can have a `_` but no `-`, and a generator's name is the other way round
today. **Generators follow packages (agreed).** The name after the `/` is then the same
for both kinds: lowercase letters, digits and `_`, starting with a letter.

- **`comline/doc-html` becomes `comline/doc_html`.** It's the only released one
  with a `-`. Its 0.1.0 keeps the old name, so the new name starts with a new release.
- **An owner can still have a `-`** (suggested), as in `acme-tools/shop`. It isn't part of
  a package's name, and GitHub's names can have a `-` but no `_`.

## Reading is plain files

```text
index/config.json             the format, and where the archives are
index/acme/go.json            every version of acme/go: hash, size, status, evidence
index/search.json             name, kind, description and newest version of everything
archives/<hash>.tar.gz
```

- **`comline component add acme/go`** reads one file, and needs no `--from`.
- **`comline component search <text>`** downloads the search file and looks through it
  on your machine. What you search for isn't sent anywhere.
- **A mirror copies files.** So does an organisation, or a
  [bundle](offline/supply.md#bundles).
- **Downloads don't depend on the publishing server.** It can be down, or replaced.
- **The index is signed,** so a mirror can't change it. Each file says when it was
  signed, so an old one is noticed.

One search file is enough for thousands of entries. After that it can be split
without changing the rest.

### Does it hold the archives?

| | For | Against |
|---|---|---|
| Only the index, archives stay with their authors ([the first idea](https://github.com/ComlineProject/package-registry/issues/1)) | almost nothing to store | a deleted repository breaks every package that names its generator |
| Only the registry's copy, as crates.io does | one place, always there | all the traffic is the registry's |
| **Both (proposed)** | the author's address first, the registry's copy when that fails | the storage, and two places to look |

The hash decides, so it doesn't matter which one answers. Requiring
[more than one source](#more-than-one-source) needs this as well.

**How crates.io does it:**

- **It holds every file itself,** and calls itself
  [a permanent archive](https://doc.rust-lang.org/cargo/reference/publishing.html).
  A crate can be 10 MB at most.
- **Files are apart from the server.** They're
  [in object storage behind two CDNs](https://github.com/rust-lang/crates.io/blob/main/docs/ARCHITECTURE.md),
  so a download normally never reaches the server.
- **There's a backup at another company,** since 2025: a daily copy at Google, owned by
  [two people who can't administer the main one](https://blog.rust-lang.org/inside-rust/2025/10/16/infrastructure-team-q3-recap-and-q4-plan/).
- **Storage isn't what grows, traffic is:** about
  [18 PB in the first half of 2026](https://opensource.datadoghq.com/projects/rust-foundation/),
  which was the estimate for the whole year. Fastly
  [gives its part for free](https://www.fastly.com/customers/rust-foundation).

### What a copy holds

| | Copied | Not copied |
|---|---|---|
| **Generator** | the `.wasm`, its manifest, its symbols and its source archive | |
| **Schema package** | its `.comline/` history and `config.idp`, and its `.ids` files | generated code |

**A generator's source archive is kept too.** For `comline-gen-rust` 0.1.0 it's 16.9 MB,
beside 0.6 MB for the generator and 5.3 MB for its symbols. A thousand versions of that
size are about 23 GB, and there won't be very many generators. With the source kept:

- anyone can [rebuild a generator](#rebuilt-by-others) and compare, even when its author
  is gone;
- a [bundle](components.md#on-the-offline-routes) can always include it;
- the registry hands out the source beside the program, as licences such as the GPL ask.

**Generated code is never stored,** since the generators that a package names can make
it again.

**Is `.comline/` enough without the `.ids` files?** Mostly:

- **It keeps what the schemas say:** every type, protocol and annotation, and the `///`
  and `//!` documentation.
- **It doesn't keep `//` comments or the layout,** and nothing turns it back into `.ids`
  files yet.
- **Consumers compile a dependency from its `.ids` files,**
  [as decided for migrations](ir-migrations/beyond-the-store.md#published-packages-and-the-registry),
  so that a package whose stored format is too old still builds.

So they're included. They're small: the largest in
[the examples](https://github.com/ComlineProject/examples) is under 1 KB.

**Still to decide:** a size limit.

## Identity

**A Comline account is its own thing,** with a number that never changes. Everything
else is linked to it:

- **Sign-in services:** GitHub, GitLab, Codeberg, or any that speaks OpenID Connect.
  Any one of them signs you in.
- **Passkeys,** so that an account doesn't need any service.
- **No passwords.** There's nothing to leak or to reuse.

Losing a GitHub account then loses nothing at Comline. Links use the service's number
for the account, never its name: a deleted name can be taken by someone else.

**Changing who can get in is the sensitive part:**

- Adding or removing a link needs a fresh sign-in, and tells every linked address.
- The last way in can't be removed.
- Recovery codes are given once, when the account is made.

The registry keeps an email address to tell people about changes, and never shows it.

### Owners

The `acme` in `acme/go` is an **owner**: one person's account, or an organisation with
members. Members can publish, and managers can change members too.

An owner can **prove links**, which its page shows: a GitHub or GitLab organisation, or
a domain, through a DNS record. That's how a reader tells the real `acme`.

**Who gets a name** needs a rule, since it no longer comes from GitHub:

| | For | Against |
|---|---|---|
| First come, as crates.io does | simple | people take names that others are known by |
| The same name at a linked service | hard to take someone's name | needs that service, and `acme` differs between GitHub and GitLab |
| **First come, except for known names (agreed)** | most people just pick one | someone [has to decide](#agreed-so-far) disputes |

"Known" means that an organisation or a domain with that name exists and is in real
use. Claiming it then needs a proven link to it. `comline` and names that look like it
are reserved.

## Publishing

1. **The owner allows a repository,** once: which service, repository and workflow may
   publish `acme/go`.
2. **That workflow asks its CI service for a short-lived token,** which says where it
   runs, and sends it with the archive. Nothing is stored in the repository.
3. **The server checks the archive:** the token is for an allowed repository, the
   version is new, the hashes match, [nothing private](#nothing-private-is-published) is
   in it, a generator describes itself in the sandbox, and a package builds with the
   generators it names.
4. **It adds the version to the index,** with the repository and commit it came from.

GitHub and GitLab have such tokens. A service without them has to wait for publishing
by hand, which needs a signing key linked to the account. Publishing to
[a directory](#a-registry-in-a-directory) is by hand from the start.

### Nothing private is published

**Agreed:** no archive and no index file holds private information about whoever made it,
such as their computer's user name, a path in their home directory, a password or an email
address. A version is final and copied to three places, so it can't be taken back later.

Where it could come from, and what would change. It's suggested where it doesn't say
"agreed":

| | Today | Change |
|---|---|---|
| **A package's history** | every [commit](../guides/ir/cas.md#commit) has the user name of whoever built it, as its `author` | Comline writes `unknown`, and the next format has no `author` |
| **Histories made before that** | they have the name already | the step to the next format takes it out (agreed), which changes the commits' hashes and no content. Publishing refuses a history that still has one |
| **A password in an address** | an address in `config.idp` can have one, and it's stored | a user name or password in an address is an error when building (agreed). An SSH address keeps its `git@` |
| **Where a package is published** | every version keeps its `publish_registries`, which can be a path on someone's computer or an internal host | a `local://` registry, or one marked `private`, is kept by name only (agreed). Older versions don't say which `https://` ones are private, so the migration asks (agreed) |
| **A generator and its symbols** | a build on someone's own computer has the paths it was built at | the build replaces those paths. Comline's releases are built in CI |
| **A generator's source archive** | it can hold files that were committed by mistake, such as a Python cache, which has the path it was made at | the same check, in binary files too |
| **The archive itself** | tar records the owner of each file | always `0/0`, as in Comline's releases |
| **The index** | | the repository, workflow and commit, and not who started the run, which a CI token also says |

**It's checked twice:** by `comline` before anything is sent, and by the server before a
version is listed. Both refuse, and name the file and the line or field. Only `comline` can
look for the user name and home path of the computer it runs on.

**A registry kept by name only** has no address in the history, nor in the `config.idp` that's
published. Publishing reads the address from the package's own `config.idp`, which isn't
changed, and the package's hash doesn't cover it. So one package can be published inside a
company and outside it. Generated docs are planned to
[do the same](auto-documentation/links-overview-highlighting.md#private-registries).

**What an author writes is published as written.** A check can't tell whether a name in a
comment or a `///` is there on purpose, so the guide to publishing has to say so.

**Still to decide:** private information that gets through anyway. Suggested: it's one more
reason [to remove an archive](#versions-are-final).

[Migrating a store](ir-migrations/running.md#verifying) checks that each commit's `author`
stays the same, so that check changes when the field goes. Core's part of all this is
[core#461](https://github.com/ComlineProject/core/issues/461).

### Versions are final

- **A version is never replaced.** The same version with other content is refused.
- **It can be marked "don't use",** with a reason. New uses are refused, and packages
  that already name it keep working, with a warning.
- **It can be withheld** while someone looks into it. The archive isn't served, the
  entry says so, and it can be undone. crates.io is
  [adding this](https://github.com/rust-lang/rfcs/blob/master/text/4016-registry-crate-unavailability.md),
  because deleting is too final to do quickly.
- **Only malware, or a legal duty, removes an archive.** The entry stays, with its hash
  and the reason, so that nobody can publish there again.

A withheld version must be withheld at its author's address too, so a client asks the
index before it downloads from either place.

crates.io also lets an owner delete a crate
[in its first 72 hours](https://crates.io/policies), or later if hardly anyone uses it.
That could be allowed here for a version that no published package names.

### Where the code lives

The CLI, the server and the language server need the same code to read the index and
check what's in it, so it can't live in the CLI alone.

| | For | Against |
|---|---|---|
| `comline-components` | it has the manifest and the store already | it's about what's installed, and has no network code |
| `comline-package-manager` (`comlinepm`) | it's meant for this | mostly unfinished, and a tool more than a library |
| **A new `comline-registry` (agreed)** | the client and the server can't disagree on the format | one more crate |

It would sit beside the server, and hold the index format, reading and checking it, and
the request that publishes. Commands, prompts and downloads stay in the CLI. What
`comlinepm` does moves there or to the CLI, and `comlinepm` ends.

## Trust

The registry gives [evidence](component-trust.md#what-is-known-isnt-who-is-trusted),
never a level. `acme/go` from the registry is unsafe until you trust it, and the prompt
shows more than today: the owner, its proven links, the commit it was built from, and
whether it's marked "don't use".

- **"Later versions" stays tied to a signing key,** not to the owner. If the owner
  changes hands, the key doesn't come with it.
- **A change of owner is shown** at the next version, even for a trusted component.
- **Comline's own** are still known by Comline's key.

## More than one source

A file that only one place has is lost with that place. So everything in the official
registry is always in several, and the number is part of what the registry shows.

### What counts as a source

- **It has the file with the right hash.** The registry downloads it again regularly
  and compares. A source that fails stops counting, and one that serves something else
  is reported.
- **It's independent.** Two addresses at the same company count once, since one outage or
  one closed account takes both. Otherwise anyone could raise their own score with ten
  domains.
- **The registry knows it.** The author, or someone who runs a mirror, registers it.

### Two scores, not one

| | Availability | Origin |
|---|---|---|
| **The question** | will I still get this file? | is this file what its author made from that source? |
| **What raises it** | independent sources | a signature, a build attested by its CI, being rebuilt by others |
| **What it can't say** | whether the file is good | whether the author is honest |

They're shown side by side and never added up. Ten mirrors of a malicious generator are
ten good copies of it, and one total would let them hide that nobody signed it. For the
same reason, no score changes a [trust level](component-trust.md#what-is-known-isnt-who-is-trusted):
that stays the person's decision, made with the scores in the prompt:

```text
  available  3 independent sources
  origin     signed, built by its repository's CI, rebuilt by 1 other
```

### The minimum

**In the official registry: three independent sources, for everything (agreed).** The registry can
provide two by itself, so an author does nothing extra:

1. where the author publishes, such as a GitHub release;
2. the registry's own copy;
3. a second copy at another provider, which is also the registry's backup.

- **A new version is listed once it has its minimum,** which takes minutes after
  publishing.
- **Falling below it later is the registry's problem,** not the user's. Its operators are
  told and add a copy. Builds go on, since the hash still protects them.
- **Other registries set their own minimum.** A company's own may be happy with one.

### Which one answers

The index lists the sources of each version. The CLI tries them in order, with a
[configured mirror](offline/supply.md#mirrors) first, and goes on to the next when one
can't be reached. Wrong content is
[an error that names the source](offline/supply.md#several-sources-per-dependency).

### Rebuilt by others

Copies show that a file is the same everywhere. A rebuild shows that it comes from the
source it claims, which is the stronger statement. With the source archives kept, the
registry or anyone else can rebuild a generator and sign that the bytes came out the same.

This works today. `comline-gen-rust` 0.1.0, rebuilt from its source archive on another
machine and without a network, is byte for byte the released file with symbols, and the
small one holds the same program. It took under four minutes, and needs the exact Rust
version that the archive names. A generator whose build
can't be repeated simply doesn't get this evidence.

## A company's own registry

It's the same files, on an internal host or in [a directory](#a-registry-in-a-directory).
An internal host can run the same server, with its own accounts.

**One owner comes from one registry.** If `acme/go` could come from either, someone could
publish a higher version of an internal name on the public one, and every build inside
the company would take it. So the user's configuration says where an owner lives:

```toml
[registries]
acme = "https://registry.acme.internal/comline"
```

- `acme/…` is then only looked for there, and never falls back to the public registry.
- Everything else comes from the public one, or its
  [mirror](offline/supply.md#mirrors).
- This is in the machine's or the organisation's configuration, not in a project, for
  the same reason as [trust](component-trust.md#where-trust-is-kept).

### A registry in a directory

An air-gapped network publishes its own packages, and may have no server to publish them
to. So a registry can be a directory, on a shared or a removable disk (agreed):

```toml
[registries]
acme = "local:///srv/comline-registry"
```

- **Publishing is by hand, from the start.** `comline` writes the archive and updates the
  index. CI can run the same command.
- **Whoever can write to the directory can publish.** There are no accounts.
- **`comline` makes all the checks** that it can make without a server. Nothing checks a
  second time.
- **Everyone who publishes has a key of their own.** The organisation's configuration lists
  the ones it trusts, as it does for [bundles](offline/supply.md#bundles).

The official registry stays CI first.

**The index is built from one small file per version (agreed),** so that two people can
publish at once, and two copies of a disk can be merged:

```text
versions/acme/shop/1.2.0-<hash>.json    one version's entry, signed by who published it
index/acme/shop.json                    built from those
archives/<hash>.tar.gz
```

- **Merging two copies is copying files.** The hash is the archive's, so a copy never
  replaces a different file. `comline` then builds the index again.
- **The same version with other content is an error.** There are two files for it then, and
  `comline` reports both and uses neither.
- **These files never change.** Marking a version "don't use" adds another signed file
  (suggested).

**When someone leaves,** their key is removed from the configuration. What they published
would then no longer be accepted, so someone else signs it again first (suggested).

## Schema packages

**Suggested on 2027-01-01, and not agreed where it doesn't say so.** Most of this page was
worked out for generators. Schema packages raise six more questions. The first and the last shape the
file format, so they're needed for [step 1](#rollout). The others can wait until step 4.

### What a package is called

A package's name is one word, its `congregation`: `shop`. A name in the registry has an
owner too, so something has to make `shop` into `acme/shop`.

| | For | Against |
|---|---|---|
| **The owner comes from publishing (agreed)** | `config.idp` stays as it is | the file doesn't say where the package is published |
| `congregation acme/shop` | one name everywhere | the name is frozen, so another owner means a new version and a new hash |
| A key of its own for the registry's name | the two can differ | every package has two names to explain |

So `acme/shop` is the owner whose repository publishes it, then the package's
`congregation`, and the server checks that they match. Another owner can take the package
over without a new version or a new hash.

**In [a directory](#a-registry-in-a-directory) there's no account** to take the owner from.
Suggested: whoever publishes the first version says it, and later versions are matched by
the package's [id](#the-packages-id).

**It's published in lowercase,** by [the rule for both kinds](#one-rule-for-names). A
`congregation` can have capitals, so one that does can't be published until it's renamed.
Otherwise two packages could differ by case alone.

**A consumer writes the full name,** with the same keys as for
[a generator](components.md#a-package-names-its-generators):

```idp title="config.idp"
dependencies = {
    shop = {
        name = "acme/shop"
        version = "1.2.0"
        hash = "blake3:…"
    }
}
```

Today a registry dependency is a `version` and a `uri`, and
[the offline proposal's example](offline/supply.md#several-sources-per-dependency) doesn't
say what the package is called there. Both would change.

### What it can depend on

| | For | Against |
|---|---|---|
| **Only packages in a registry (suggested)** | everything a build needs has its [three sources](#the-minimum) | dependencies have to be published first |
| Git dependencies too | nothing has to be published first | one deleted repository breaks every package built on it |
| Git dependencies, copied into the archive | the same, and nothing breaks | the registry hands out packages that their owners never published |

- **In the official registry,** every dependency has to be there too. A company's
  registry also accepts those from the public one.
- **A path dependency is always refused,** since nobody else has that path.
- **`std` doesn't count:** it comes with the toolchain.

**Still to decide:** packages developed side by side depend on each other by `path`.
Cargo lets a dependency have a path and a version, and leaves the path out when it
publishes. Here an entry has one source. The same could work, since a package's hash
[doesn't cover its dependency entries](ir-migrations/hashes-and-history.md#the-hashes-that-depend-on-the-ir).

### What a new version has to follow

A version's [wire numbers](../reference/versioning.md#number), and the release where each
protocol last broke, come from the history before it. If a package started over under the
same name, its numbers could stand for other functions than they did before.

So the server would check that:

- **it's a release,** not a `-dev` build;
- **its history holds the versions published before it,** with the same content. Content,
  and not the commits' hashes, because
  [migrating a store](ir-migrations/hashes-and-history.md#object-hashes) changes those.

A lost `.comline/` can then be fetched back from the registry. One that was reset can't
go on under the same name.

**Still to decide:** fixing an older version. A `1.2.1` made after `2.0.0` doesn't hold
`2.0.0` in its history. Suggested: it's allowed if it follows `1.2.0` and adds no protocol
or function, since it then gives out no new numbers.

### The package's id

[core#119](https://github.com/ComlineProject/core/issues/119) decided that a copied package
has to change its `id`, "which the registry enforces". Suggested:

- **A new package's id can't belong to another package** in that registry.
- **Later versions keep it.** Changing it is
  [a major change](../reference/package/manifest.md#keys), and the new one has to be unused
  too.
- **A renamed package keeps its id** under its new name. The old name's entry says where
  it went, and nobody else can take it.

The search file lists the ids, so a company's registry can also compare with the public one.

**Still to decide:** an id isn't secret, so someone could publish a copy of a package from
Git, with its id, before its author does. Suggested: it's settled like
[a dispute over a name](#agreed-so-far).

### Which registry it comes from

Three places name a registry:

| Where | Whose it is | What it says |
|---|---|---|
| [`[registries]`](#a-companys-own-registry) | the user's configuration | the one registry that an owner lives in |
| [`sources`](offline/supply.md#several-sources-per-dependency) | a package that depends on it | where to fetch it, which can be several registries |
| `publish_registries` | the package itself | where it's published, which can be several |

"One owner comes from one registry" seems to rule out the other two. Suggested: each
answers a different question, as in
[choosing and getting](offline/fetching.md#choosing-and-getting).

- **Choosing a version** asks only the registry that `[registries]` gives for the owner, or
  else the public one. This is where a higher version of an internal name would do harm.
- **Getting a pinned version** can use any of its `sources`, since the hash decides. For an
  owner in `[registries]`, only that registry and its mirrors are asked, because every
  source that's asked learns the name.
- **`publish_registries`** is only read when publishing.

The official registry also has two names: `comline` in `sources` and mirrors, and
`std::publish::MAINSTREAM_REGISTRY` in `publish_registries`. Both should mean the address
that the toolchain knows, so that moving the registry changes no package.

### What the files say

**There are two hashes, and the index needs both:**

- **The archive's** is over its bytes. It finds the file, as in `archives/<hash>.tar.gz`.
- **The one that `config.idp` names** is the `.wasm`'s for a generator. For a package it's
  over [its compiled content](offline/fetching.md#hashes), so that a Git checkout has the
  same one.

Each version's entry in the index would have:

| | Generator | Schema package |
|---|---|---|
| **What it is** | kind, name, version | the same, and its id |
| **The archive** | hash, size, sources | the same |
| **The hash to name** | the `.wasm`'s | the compiled content's, and the IR format it was made in |
| **Status** | usable, "don't use", withheld or removed, and why | the same |
| **Evidence** | repository, commit, signature, attestation | the same |
| **To choose by** | languages, and the IR format it reads | edition, languages with their generators, dependencies with their versions and hashes |

With the dependencies in the index, `comline deps add` can show everything a package
brings along, and `comline fetch` can list it, before anything is downloaded.

**A package's archive** holds `config.idp`, the `.ids` files, `.comline/`, and a manifest.
The manifest states the history's IR format, so that a tool can
[refuse a newer one without reading it](ir-migrations/beyond-the-store.md#published-packages-and-the-registry).
It should be the generators' manifest with another kind, so that one reader handles both.

## Alternatives

| | Weakness |
|---|---|
| Git tags and `--from` (today) | nothing can be searched, and a name means nothing |
| A list in a Git repository, changed by pull request | someone reviews every entry, and it has no owners |
| Another registry that exists, such as an OCI one | stores files well, but knows nothing of owners, languages or proofs |
| A server that answers every request | every download and mirror depends on it |

## Rollout

1. **The file format,** with Comline's two generators in it, served as a static site.
   `add` and `search` read it.
2. **Identity and owners.**
3. **Publishing from CI,** for generators, and by hand to a directory.
4. **Schema packages,** and registry dependencies in core.
5. **The website.**
6. **Proofs:** newer generators run over published packages.

Step 1 settles [the files for each version](#a-registry-in-a-directory) too, since they're
part of the format. It needs no server and no accounts, so it can come long before 1.0.

Comline's generators are on GitHub today, which is one source. A static site hosted there
too is no second one, so step 1 also needs a place elsewhere.

## What hosting needs

Listed first, so that a host and its cost can be chosen from it later:

| Part | Needs | Starts at step |
|---|---|---|
| Index and search file | a static host, HTTPS, short caching | 1 |
| Signing the index | a key that isn't on the web host | 1 |
| Archives | object storage, a CDN, old versions kept | 1 |
| Second copy | another provider, administered by other people | 1 |
| Checking the sources | a job that downloads and compares, on a schedule | 1 |
| Accounts and owners | a server, a database and its backup, sending email | 2 |
| Publishing | the server, and a sandbox that runs generators | 3 |
| Proofs | machines that build packages now and then | 6 |
| People | someone to answer reports of malware, and disputes | 2 |

## Where it could be hosted

**Suggested on 2027-01-02, not agreed.** Limits are the providers' own from that day, except
where it says otherwise, and they change often.

The files and the server need very different things. Nobody needs the server to install
something, so it can be small, and can sleep when nobody publishes.

**A domain of its own comes first.** The toolchain has the registry's address built in, so
with its own domain the registry can change hosts without breaking anyone. It's the one part
that always costs something.

### The files

| Source | Where | Free | To know |
|---|---|---|---|
| 1 | GitHub releases, as today | no stated limit on the total | [2 GiB per file](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) |
| 2, the registry's copy and the index | [Cloudflare R2](https://developers.cloudflare.com/r2/pricing/) | 10 GB, and downloads cost nothing | needs [a domain](https://developers.cloudflare.com/r2/buckets/public-buckets/) for real use. Reported to need a card or PayPal, with no spending cap |
| 3, the backup | [Backblaze B2](https://www.backblaze.com/cloud-storage/pricing) | 10 GB | free downloads are limited to three times what's stored |

These are [three independent sources](#the-minimum). A generator's version is about 22 MB with
its symbols and source, so 10 GB holds about 450 of them. The eight released so far take about
180 MB.

### The server

| | For | Against |
|---|---|---|
| **[Google Cloud Run](https://docs.cloud.google.com/free/docs/free-cloud-features) and a [Neon](https://neon.com/docs/introduction/plans) database (suggested)** | free at this size, and no machine to keep updated | needs a billing account. Neon's free plan can restore 6 hours back, so it needs a backup of its own |
| A small rented server | simple, for a few euros a month | someone has to keep it updated and secure |
| [Oracle's free server](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) | the largest free one | Oracle can take it back when it's idle, which a quiet registry is |

If it outgrows these, [Fastly](https://www.fastly.com/fast-forward) and
[Cloudflare](https://blog.cloudflare.com/expanding-our-support-for-oss-projects-with-project-alexandria/)
support open source projects that apply.

### Keeping it safe

- **No host is trusted.** The index is signed, so whoever gets into the storage can't swap a
  file unnoticed.
- **The main signing key is on no host.** In step 1 a maintainer signs on their own computer.
  Publishing from CI needs a key that's online, so the main key signs a short-lived one for
  that.
- **Each provider has an account of its own,** with a passkey. The backup's is best held by
  another person.
- **Files are locked against changes and deletion,** which
  [R2](https://developers.cloudflare.com/r2/buckets/bucket-locks/) and
  [B2](https://www.backblaze.com/docs/cloud-storage-object-lock) both offer. The lock is for a
  limited time, because [malware has to be removable](#versions-are-final).
- **Generators are checked on a machine without keys,** apart from the server. GitHub's
  runners are
  [free for public repositories](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

## Open questions

- **Who pays for hosting, and where is it?** There's [a suggestion](#where-it-could-be-hosted)
  that costs little more than a domain. Step 1 already needs the domain, and a second host
  besides GitHub.
- **How do schema packages fit in?** Where their owner comes from is agreed. Five questions
  are left, each with a suggestion, in [Schema packages](#schema-packages): their
  dependencies, their history, their ids, which registry they come from, and what the files
  say.
