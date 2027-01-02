#!/usr/bin/env python3
"""Render what the wire profiles' facts are, and what the official ones state.

- **The facts** each kind of profile states, with what each value means, are the
  specification's catalog's (`catalog/gen/catalog.json`), at the revision core
  pins (`comline-catalog` in `core/Cargo.toml`): core holds a declared profile
  to those facts, so they're what the pages have to list.
- **The official profiles** are embedded in core, at
  `core_stdlib/packages/comline/`: a `config.idp` declaring each format,
  envelope and handshake, and the profiles themselves (`profiles/<name>.json`),
  copied from the runtime's conformance corpus where they're proven.

Each table goes between its markers, `<!-- <name>:start -->` and
`<!-- <name>:end -->`, in the pages `tables` lists. An official profile's own
page, `reference/wire/<kind>s/<name>.md`, has its facts between `facts` markers;
a profile with no page is skipped.

The profiles written out in the pages under `developer/extending/` are checked
against the same facts, so an example is one core takes.

With `--check` it writes nothing and fails if a page differs, which is how CI
catches drift.

No Rust build: the files are read from a core checkout if one is at hand,
otherwise fetched from GitHub, as the catalog always is. Stdlib only.

    python3 scripts/sync-official-wire.py                  # rewrite the pages
    python3 scripts/sync-official-wire.py --check          # fail on drift
    python3 scripts/sync-official-wire.py --checkout ../core
    python3 scripts/sync-official-wire.py --rev <sha>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from fetch import fetch_or_exit

ROOT = Path(__file__).resolve().parent.parent
WIRE = ROOT / "docs/docs/reference/wire"
OFFICIAL = WIRE / "official-wire-profiles.md"
FACTS = ROOT / "docs/docs/reference/facts/index.md"
EXTENDING = ROOT / "docs/docs/developer/extending"
RAW = "https://raw.githubusercontent.com/ComlineProject"
PACKAGE = "core_stdlib/packages/comline"
KINDS = ["format", "envelope", "handshake"]

# `"comline.packed@1" = { kind = "format" profile = "profiles/comline.packed@1.json" ...`
ENTRY_RE = re.compile(
    r'"(?P<name>[^"]+)"\s*=\s*\{\s*kind\s*=\s*"(?P<kind>[a-z]+)"\s*profile\s*=\s*"(?P<profile>[^"]+)"'
)

# `comline-catalog = { git = "...", rev = "<sha>" }`
CATALOG_RE = re.compile(r'^comline-catalog\s*=.*\brev\s*=\s*"([0-9a-f]{40})"', re.MULTILINE)

JSON_BLOCK_RE = re.compile(r"^```json[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)


def read(path: str, checkout: Path | None, rev: str) -> str:
    """Read a file of core from a local checkout, else fetch it."""
    if checkout:
        local = checkout / path
        if not local.exists():
            sys.exit(f"error: {local} not found; is --checkout a `core` checkout?")
        return local.read_text(encoding="utf-8")

    return fetch_or_exit(f"{RAW}/core/{rev}/{path}").decode("utf-8")


def catalog_facts(checkout: Path | None, rev: str) -> dict[str, dict]:
    """The catalog's facts by id, in its order, at the revision core pins."""
    pinned = CATALOG_RE.search(read("core/Cargo.toml", checkout, rev))
    if not pinned:
        sys.exit("error: core/Cargo.toml doesn't pin `comline-catalog` to a revision")
    catalog = json.loads(fetch_or_exit(f"{RAW}/specification/{pinned[1]}/catalog/gen/catalog.json"))
    return catalog["facts"]


def of_kind(facts: dict[str, dict], kind: str) -> list[str]:
    return [name for name, fact in facts.items() if fact["applies_to"] == kind]


def entries(checkout: Path | None, rev: str) -> list[dict]:
    """Every official wire entry, in declaration order, with its profile."""
    manifest = read(f"{PACKAGE}/config.idp", checkout, rev)
    found = []
    for match in ENTRY_RE.finditer(manifest):
        profile = json.loads(read(f"{PACKAGE}/{match['profile']}", checkout, rev))
        if profile["name"] != match["name"] or profile["kind"] != match["kind"]:
            sys.exit(f"error: {match['profile']} doesn't describe {match['kind']} `{match['name']}`")
        found.append(profile)
    if not found:
        sys.exit("error: no wire entries found in the official package's config.idp")
    return found


def value(fact: dict | None) -> str:
    if fact is None:
        return "not stated"
    v = fact["value"]
    if v is True:
        return "true"
    if v is False:
        return "false"
    return f"`{v}`"


def stated(fact: dict, profile_fact: dict | None) -> str:
    """The value a profile states for a fact, with what that value means."""
    written = value(profile_fact).strip("`")
    meaning = fact["values"].get(written)
    return f"`{written}`: {meaning}" if meaning else value(profile_fact)


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return lines


def facts_table(facts: dict[str, dict], kind: str) -> str:
    """What each fact of `kind` says, and what each of its values means."""
    rows = []
    for name in of_kind(facts, kind):
        fact = facts[name]
        values = "<br>".join(f"`{v}`: {meaning}" for v, meaning in fact["values"].items())
        rows.append([f"`{name}`", fact["description"], values])
    return "\n".join(table(["Fact", "Says", "Values"], rows))


def profile_table(profile: dict, facts: dict[str, dict]) -> str:
    """What one profile states for each fact of its kind."""
    rows = [
        [f"`{name}`", facts[name]["description"], stated(facts[name], profile["facts"].get(name))]
        for name in of_kind(facts, profile["kind"])
    ]
    return "\n".join(table(["Fact", "Says", "Value"], rows))


def profiles_tables(found: list[dict], facts: dict[str, dict]) -> str:
    """What each official profile states, a table for each kind."""
    out = []
    for kind in KINDS:
        names = of_kind(facts, kind)
        header = [kind] + [f"`{f}`" for f in names]
        rows = [
            [f"`{p['name']}`"] + [value(p["facts"].get(f)) for f in names]
            for p in found
            if p["kind"] == kind
        ]
        out += [f"### {kind.capitalize()}s", "", *table(header, rows), ""]
    return "\n".join(out).rstrip()


def tables(found: list[dict], facts: dict[str, dict]) -> dict[Path, dict[str, str]]:
    """Each page's tables, by the name in their markers."""
    pages = {OFFICIAL: {"wire": profiles_tables(found, facts)}, FACTS: {}}
    for kind in KINDS:
        table_of = facts_table(facts, kind)
        pages[FACTS][f"{kind}-facts"] = table_of
        pages[EXTENDING / f"{kind}s.md"] = {f"{kind}-facts": table_of}
    for profile in found:
        page = WIRE / f"{profile['kind']}s" / f"{profile['name']}.md"
        if page.exists():
            pages[page] = {"facts": profile_table(profile, facts)}
    return pages


def fill(page: Path, text: str, name: str, content: str) -> str:
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    a, b = text.find(start), text.find(end)
    if a < 0 or b < 0:
        sys.exit(f"error: {page.relative_to(ROOT)} has no {start} ... {end} markers")
    note = "<!-- Rendered by scripts/sync-official-wire.py - don't edit by hand. -->"
    return "\n".join([text[:a] + start, note, "", content, "", text[b:]])


def example_errors(page: Path, facts: dict[str, dict]) -> list[str]:
    """What core would refuse in the profiles `page` writes out."""
    errors = []
    for block in JSON_BLOCK_RE.findall(page.read_text(encoding="utf-8")):
        try:
            profile = json.loads(block)
        except ValueError:
            continue
        if not isinstance(profile, dict) or not {"name", "kind", "facts"} <= profile.keys():
            continue

        known = of_kind(facts, profile["kind"])
        where = f"{page.relative_to(ROOT)}: the profile of `{profile['name']}`"
        for name, stated in profile["facts"].items():
            written = value(stated).strip("`")
            if name not in known:
                errors.append(f"{where} states `{name}`, which isn't a fact of a {profile['kind']} profile")
            elif written not in facts[name]["values"]:
                errors.append(f"{where} has `{name}` as `{written}`, which isn't one of its values")
        # A handshake's profile may leave a fact out.
        if profile["kind"] != "handshake":
            missing = [name for name in known if name not in profile["facts"]]
            errors += [f"{where} doesn't state `{name}`" for name in missing]
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="write nothing; fail if a page is out of date")
    parser.add_argument("--checkout", type=Path, help="a local `core` checkout to read instead of fetching")
    # `core`'s default branch is `master`.
    parser.add_argument("--rev", default="master", help="core revision to fetch (default: master)")
    args = parser.parse_args()

    facts = catalog_facts(args.checkout, args.rev)
    outdated = []
    for page, contents in tables(entries(args.checkout, args.rev), facts).items():
        text = page.read_text(encoding="utf-8")
        updated = text
        for name, content in contents.items():
            updated = fill(page, updated, name, content)
        if updated == text:
            continue
        outdated.append(str(page.relative_to(ROOT)))
        if not args.check:
            page.write_text(updated, encoding="utf-8")
            print(f"wrote {outdated[-1]}")

    errors = [error for page in sorted(EXTENDING.glob("*.md")) for error in example_errors(page, facts)]
    print("\n".join(errors), end="\n" if errors else "")

    if args.check and outdated:
        print(f"Out of date with core's wire profiles: {', '.join(outdated)};")
        print("regenerate with `python3 scripts/sync-official-wire.py`.")
        return 1
    if errors:
        return 1
    if args.check:
        print("The wire profile tables and examples match core.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
