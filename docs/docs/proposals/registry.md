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
| Only the registry's copy | one place, always there | all the traffic is the registry's |
| **Both (proposed)** | the author's address first, the registry's copy when that fails | the storage |

The hash decides, so it doesn't matter which one answers.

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
| First come | simple | people take names that others are known by |
| The same name at a linked service | hard to take someone's name | needs that service, and `acme` differs between GitHub and GitLab |
| **First come, except for known names (proposed)** | most people just pick one | someone has to decide disputes |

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
- **Only malware, or a legal duty, removes an archive.** The entry stays, with its hash
  and the reason, so that nobody can publish there again.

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

## Open questions

1. **Does the registry hold a copy of every archive?** Proposed: yes, beside the
   author's address.
2. **Who gets a name?** Proposed: first come, except for known names.
3. **Is publishing a `comline` command,** or does it stay in `comlinepm`? Proposed: a
   `comline` command, so there's one tool to install in CI.
4. **Who pays for hosting, and where is it?** Plain files keep it small, but the
   copies of the archives grow.
5. **Who decides** disputes over names, and removals?
