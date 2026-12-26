# The registry

Status: **draft** · builds on [Components](components.md),
[Trusting components](component-trust.md) and
[Offline and air-gapped use](offline/index.md) · for
[1.0](../conduct/readiness.md)

**The question.** Where do published generators and schema packages live, who owns
their names, and how does something get published, so that people can find and use
them, mirrors and companies can run their own, and nothing is trusted just for being
there?

In short:

1. **Reading is plain files:** an index and archives, which any web host can serve.
   Only publishing needs a server.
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
- The registry [doesn't copy the source code](#what-a-copy-holds) that generators are
  built from.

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
| **Both (leaning)** | the author's address first, the registry's copy when that fails | the storage, and two places to look |

The hash decides, so it doesn't matter which one answers. Agreed at first glance, and
to be thought through further.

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
| **Generator** | the `.wasm`, its manifest and its symbols | the archive of the Rust code it's built from |
| **Schema package** | its `.comline/` history and `config.idp`, and its `.ids` files (proposed) | generated code |

**A generator's source archive stays with its author.** For `comline-gen-rust` 0.1.0
it's 16.9 MB, mostly other people's crates, beside 0.6 MB for the generator and 5.3 MB
for its symbols. A thousand versions of that size are about 6 GB without it, and 23 GB
with it. Its hash is in the manifest, so a copy from anywhere can be checked. A
[bundle](components.md#on-the-offline-routes) that needs the source gets it from the
author, so it can't be added once the author's copy is gone.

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

So the proposal is to include them. They're small: the largest in
[the examples](https://github.com/ComlineProject/examples) is under 1 KB.

**Still to decide:** a size limit, and who holds the backup.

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
| **First come, except for known names (agreed)** | most people just pick one | someone has to decide disputes |

"Known" means that an organisation or a domain with that name exists and is in real
use. Claiming it then needs a proven link to it. `comline` and names that look like it
are reserved.

## Publishing

1. **The owner allows a repository,** once: which service, repository and workflow may
   publish `acme/go`.
2. **That workflow asks its CI service for a short-lived token,** which says where it
   runs, and sends it with the archive. Nothing is stored in the repository.
3. **The server checks the archive:** the token is for an allowed repository, the
   version is new, the hashes match, a generator describes itself in the sandbox, and
   a package builds with the generators it names.
4. **It adds the version to the index,** with the repository and commit it came from.

GitHub and GitLab have such tokens. A service without them has to wait for publishing
by hand, which needs a signing key linked to the account.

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

## A company's own registry

It's the same files, on an internal host. Publishing there can be the same server, or a
script that writes the files. Its accounts are its own.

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
3. **Publishing from CI,** for generators.
4. **Schema packages,** and registry dependencies in core.
5. **The website.**
6. **Proofs:** newer generators run over published packages.

Step 1 needs no server and no accounts, so it can come long before 1.0.

## What hosting needs

Listed first, so that a host and its cost can be chosen from it later:

| Part | Needs | Starts at step |
|---|---|---|
| Index and search file | a static host, HTTPS, short caching | 1 |
| Signing the index | a key that isn't on the web host | 1 |
| Archives | object storage, a CDN, old versions kept | 1, if copies are held |
| Backup | another provider, other people's access | 1, if copies are held |
| Accounts and owners | a server, a database and its backup, sending email | 2 |
| Publishing | the server, and a sandbox that runs generators | 3 |
| Proofs | machines that build packages now and then | 6 |
| People | someone to answer reports of malware, and disputes | 2 |

## Open questions

1. **Does the registry hold a copy of every archive?** Leaning yes, see
   [above](#does-it-hold-the-archives).
2. **Does a published package include its `.ids` files?** Proposed: yes, see
   [above](#what-a-copy-holds).
3. **Who pays for hosting, and where is it?** After the list above is complete.
4. **Who decides** disputes over names, and removals? At crates.io its team does, and the
   Rust Foundation decides legal matters.
