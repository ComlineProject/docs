#!/usr/bin/env python3
"""Keep the Reference → Languages pages in step with what conformance proved.

Two conformance suites feed the pages:

- the code generators': the specification holds the catalog of features (its
  `codegen.json`, see `CATALOG`), generation the fixture corpus and a
  generator-agnostic harness, and each generator runs the harness against its
  own goldens and writes its own `features.json` at its repository root (see
  `GENERATORS`), a claims report with one subject; this joins them;
- `ComlineProject/runtime`'s wire corpus (`runtime/conformance/`) checks every
  runtime's claims; each runtime writes a report (see `RUNTIMES`), a claims
  report with one subject.

Both kinds of report are langsframew claims reports
(`{ format: 1, subjects: [{ name, claims }] }`, specification 0.19).

Each runtime's verification results sit next to its support table: the
divergence classes a runtime is known to have from the reference
(`known-divergences.json`, see `DIVERGENCES`), its benchmark results
(`<lang>.bench.json`, see `BENCHES`) and its fuzzing results
(`<lang>.fuzz.json`, see `FUZZ`). A report that isn't published yet is not an
error: the page says so, and the section fills in once the runtime publishes
it. Rust's CI publishes its bench and fuzz reports to the runtime repository's
`reports` branch, not to `main`, which only takes pull requests.

The benchmark and fuzzing results change with every runtime push and every
nightly run, so they aren't committed: `--render-reports` writes them to
`docs/_generated/reports/<name>.{bench,fuzz}.md` (ignored by git) at site
build time, and the pages include those files with `--8<--`. That mode never
fails on a fetch: a report that 404s, times out or doesn't parse renders as
"not published yet". The default mode and `--check` don't touch them.

This renders, on `reference/languages/`:

- `index.md`: the code generation matrix (`<!-- matrix:start -->` ...
  `<!-- matrix:end -->`) and the runtime matrix (`runtime-matrix`);
- `<name>.md`: that language's code generation table (`codegen`) and runtime
  table (`runtime`), and divergences (`divergences`).

Issue references (`core#96`) become links. A generator or runtime with no page
of its own is an error that names the page to add.

    python3 scripts/sync-language-support.py            # rewrite the pages
    python3 scripts/sync-language-support.py --check    # exit 1 on drift
    python3 scripts/sync-language-support.py \\
        --generator rust=../comline-rust/features.json \\
        --generator typescript=../comline-typescript/features.json \\
        --generator-features ../specification/codegen.json \\
        --runtime-features ../runtime/runtime/conformance/spec/features.json \\
        --runtime-report rust=../runtime/runtime/conformance/reports/rust.json \\
        --divergences typescript=../comline-typescript/runtime/known-divergences.json
    python3 scripts/sync-language-support.py --render-reports   # at build time
    python3 scripts/sync-language-support.py --render-reports \\
        --bench rust=rust.bench.json --fuzz rust=rust.fuzz.json

Stdlib only: no Rust toolchain needed, so CI runs it per pull request.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "docs/docs/reference/languages"
# Where `--render-reports` writes; the pages include it relative to `docs/`,
# which is `pymdownx.snippets`' base path when the site builds from there.
GENERATED = ROOT / "docs/_generated/reports"
# A build-time fetch gives up quickly: the build must not hang on GitHub.
BUILD_TIMEOUT = 10
RAW = "https://raw.githubusercontent.com/ComlineProject/{repo}/{rev}/{path}"
NOTICE = (
    "<!-- Rendered from each code generator's features.json by "
    "scripts/sync-language-support.py - don't edit by hand. -->"
)
RUNTIME_NOTICE = (
    "<!-- Rendered from ComlineProject/runtime's conformance corpus and each runtime's report by "
    "scripts/sync-language-support.py - don't edit by hand. -->"
)

# Where each language's code generator publishes its features.json, on the
# repository's default branch: (repository, path in it). The order is the
# order of the columns.
GENERATORS = {
    "rust": ("comline-rust", "features.json"),
    "typescript": ("comline-typescript", "features.json"),
}
# The features every generator's claims are against, on the specification's
# default branch: (repository, revision, path in it).
CATALOG = ("specification", "HEAD", "codegen.json")

# The wire corpus, and where each language's runtime writes its report:
# (repository, path in it).
CORPUS = ("runtime", "runtime/conformance/spec/features.json")
VECTORS = "https://github.com/ComlineProject/runtime/blob/main/runtime/conformance/spec/vectors/{id}.json"
RUNTIMES = {
    "rust": ("runtime", "runtime/conformance/reports/rust.json"),
    "typescript": ("comline-typescript", "runtime/conformance-report.json"),
}

# Verification results: (repository, revision, path in it); a revision of
# None is `--runtime-rev`. A runtime with no entry has none to show (Rust is
# the reference the others are compared against, so it has no divergences
# file). A report that isn't there yet (HTTP 404) is shown as "not published
# yet". Each runtime's are on its repository's `reports` branch: its CI
# commits them there from `main` (bench, every push) and its nightly run,
# since `main` itself only takes pull requests.
REPORTS_BRANCH = "reports"
DIVERGENCES = {
    "typescript": ("comline-typescript", None, "runtime/known-divergences.json"),
}
BENCHES = {
    "rust": ("runtime", REPORTS_BRANCH, "rust.bench.json"),
    "typescript": ("comline-typescript", REPORTS_BRANCH, "typescript.bench.json"),
}
FUZZ = {
    "rust": ("runtime", REPORTS_BRANCH, "rust.fuzz.json"),
    "typescript": ("comline-typescript", REPORTS_BRANCH, "typescript.fuzz.json"),
}
REPORT_URL = "https://github.com/ComlineProject/{repo}/blob/{rev}/{path}"
# Column titles for a bench report's metrics (format 2), and what each counts,
# by runtime.
BENCH_METRICS = {
    "instructions": "Instructions",
    "instructions-opt": "Instructions, optimized",
}
BENCH_METRIC_NOTES = {
    "rust": {
        "instructions": "instructions executed: deterministic, so they compare exactly.",
    },
    "typescript": {
        "instructions": "instructions executed with the JIT's optimizing tier off: exact run to run, so they track the runtime's own changes.",
        "instructions-opt": "the same after warm-up with the optimizing tier on: closest to real use, and what the ratio to Rust compares.",
    },
}
VERIFY_NOTICE = (
    "<!-- Rendered from each runtime's verification reports by "
    "scripts/sync-language-support.py - don't edit by hand. -->"
)

# Repositories an issue reference may name; anything else is left as text
# (`rust#1.70.0` is a target, not an issue).
REPOS = ("core", "generation", "cli", "comline-rust", "comline-typescript", "language-server", "runtime", "docs")
ISSUE_RE = re.compile(r"\b(" + "|".join(re.escape(r) for r in REPOS) + r")#(\d+)\b(?![\d.])")

STATES = {
    "supported": "✅ supported",
    "partial": "🟡 partial",
    "ignored": "⚪ ignored",
    "unsupported": "❌ unsupported",
    "not_reported": "❔ not reported",
}

# A feature the corpus has and a runtime's report doesn't mention yet: its
# report predates the feature.
NOT_REPORTED = {"state": "not_reported"}


def read_json(file: Path | None, repo: str, rev: str, path: str) -> dict:
    if file:
        return json.loads(file.read_text(encoding="utf-8"))
    url = RAW.format(repo=repo, rev=rev, path=path)
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        sys.exit(f"error: fetching {url} failed ({error.code} {error.reason})")
    except urllib.error.URLError as error:
        sys.exit(f"error: fetching {url} failed ({error.reason})")


def read_optional_json(file: Path | None, repo: str, rev: str, path: str) -> dict | None:
    """Like `read_json`, but `None` for a report that isn't published (404)."""
    if file:
        return json.loads(file.read_text(encoding="utf-8"))
    url = RAW.format(repo=repo, rev=rev, path=path)
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        sys.exit(f"error: fetching {url} failed ({error.code} {error.reason})")
    except urllib.error.URLError as error:
        sys.exit(f"error: fetching {url} failed ({error.reason})")


def fetch_report(repo: str, rev: str, path: str) -> dict | None:
    """A published report, or `None` for anything that keeps it from the page
    (404, network error, timeout, bad JSON): a build-time fetch never fails
    the build. Anything but a 404 is warned about."""
    url = RAW.format(repo=repo, rev=rev, path=path)
    try:
        with urllib.request.urlopen(url, timeout=BUILD_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code != 404:
            print(f"::warning::fetching {url} failed ({error.code} {error.reason}); rendering it as not published")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        print(f"::warning::fetching {url} failed ({error}); rendering it as not published")
    return None


def only_subject(doc: dict, name: str, what: str) -> dict:
    """The one subject of a claims report, which must be `name`."""
    names = [subject["name"] for subject in doc["subjects"]]
    if names != [name]:
        sys.exit(f"error: {name}'s {what} should hold one subject, `{name}`, not {names}")
    return doc["subjects"][0]


def join_generators(catalog: dict, files: dict[str, dict]) -> dict:
    """The catalog's features, and each generator's claims as its `support`,
    in `GENERATORS` order."""
    generators = []
    for name, doc in files.items():
        subject = only_subject(doc, name, "features.json")
        generators.append({"name": name, "version": subject["version"], "support": subject["claims"]})
    return {"features": catalog["features"], "generators": generators}


def runtime_report(name: str, doc: dict) -> dict:
    """A runtime's claims as its `support`."""
    return {"runtime": name, "support": only_subject(doc, name, "report")["claims"]}


def link_issues(text: str) -> str:
    return ISSUE_RE.sub(lambda m: f"[{m[0]}](https://github.com/ComlineProject/{m[1]}/issues/{m[2]})", text)


def cell(text: str) -> str:
    return link_issues(text).replace("|", "\\|")


def state_with_detail(claim: dict) -> str:
    out = STATES[claim["state"]]
    if claim.get("note"):
        out += f": {claim['note']}"
    if claim.get("tracking"):
        out += f" ({claim['tracking']})"
    return cell(out)


def proof(claim: dict) -> str:
    return ", ".join(f"`{fixture}`" for fixture in claim.get("proven_by") or []) or "—"


def matrix(report: dict) -> str:
    generators = report["generators"]
    lines = ["| Feature | " + " | ".join(f"[{g['name']} {g['version']}]({g['name']}.md)" for g in generators) + " |"]
    lines.append("|---|" + "---|" * len(generators))
    for feature in report["features"]:
        row = [f"{feature['title']} <br><sub>`{feature['id']}`</sub>"]
        row += [state_with_detail(g["support"][feature["id"]]) for g in generators]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def language_table(report: dict, generator: dict) -> str:
    lines = [
        f"Generator `{generator['name']}#{generator['version']}`.",
        "",
        "| Feature | What it covers | State | Proven by |",
        "|---|---|---|---|",
    ]
    for feature in report["features"]:
        claim = generator["support"][feature["id"]]
        lines.append(
            f"| {feature['title']} <br><sub>`{feature['id']}`</sub> | {cell(feature['description'])} "
            f"| {state_with_detail(claim)} | {proof(claim)} |"
        )
    return "\n".join(lines)


def runtime_state(claim: dict) -> str:
    out = state_with_detail(claim)
    if claim.get("failing"):
        out += " <br>fails: " + ", ".join(f"`{case}`" for case in claim["failing"])
    return out


def runtime_proof(feature: str, claim: dict) -> str:
    n = len(claim.get("proven_by") or [])
    if not n:
        return "—"
    return f"[{n} case{'s' if n != 1 else ''}]({VECTORS.format(id=feature)})"


def runtime_matrix(corpus: dict, reports: dict[str, dict]) -> str:
    lines = ["| Feature | " + " | ".join(f"[{name}]({name}.md#runtime)" for name in reports) + " |"]
    lines.append("|---|" + "---|" * len(reports))
    for feature in corpus["features"]:
        row = [f"{feature['title']} <br><sub>`{feature['id']}`</sub>"]
        row += [state_with_detail(report["support"].get(feature["id"], NOT_REPORTED)) for report in reports.values()]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def runtime_table(corpus: dict, report: dict) -> str:
    lines = [
        f"Runtime `{report['runtime']}`.",
        "",
        "| Feature | What it covers | State | Proven by |",
        "|---|---|---|---|",
    ]
    for feature in corpus["features"]:
        claim = report["support"].get(feature["id"], NOT_REPORTED)
        lines.append(
            f"| {feature['title']} <br><sub>`{feature['id']}`</sub> | {cell(feature['description'])} "
            f"| {runtime_state(claim)} | {runtime_proof(feature['id'], claim)} |"
        )
    return "\n".join(lines)


def divergences_table(name: str, report: dict | None) -> str:
    if name not in DIVERGENCES:
        return (
            "The Rust runtime is the reference the others are compared against, so it has no "
            "divergence classes of its own: a difference is the other runtime's to explain."
            if name == "rust"
            else "No divergences are tracked for this runtime."
        )
    repo, rev, path = DIVERGENCES[name]
    if report is None:
        return f"No divergence list is published yet: it will appear here once the runtime checks in `{path}`."
    classes = report["classes"]
    source = f"[`{path.rsplit('/', 1)[-1]}`]({REPORT_URL.format(repo=repo, rev=rev or 'main', path=path)})"
    if not classes:
        return f"No known divergences from the reference ({source})."
    lines = [
        f"Where `{report['runtime']}` and the reference are known to answer differently, from {source}. "
        "The differential tests report a difference in one of these classes and fail on any other.",
        "",
        "| Class | What differs | Issue |",
        "|---|---|---|",
    ]
    for cls, info in classes.items():
        lines.append(f"| `{cls}` | {cell(info['note'])} | {cell(info['issue'])} |")
    return "\n".join(lines)


def not_published(what: str, repo: str, rev: str | None, path: str) -> str:
    link = f"[`{path}`]({REPORT_URL.format(repo=repo, rev=rev or 'main', path=path)})"
    if rev is None:
        return f"No {what} are published yet: they will appear here once the runtime checks in {link}."
    return f"No {what} are published yet: they will appear here once the runtime's CI publishes {link} on its `{rev}` branch."


def bench_table(name: str, report: dict | None) -> str:
    repo, rev, path = BENCHES[name]
    source = REPORT_URL.format(repo=repo, rev=rev or "main", path=path)
    if report is None:
        return not_published("benchmark results", repo, rev, path)
    file = f"[`{path.rsplit('/', 1)[-1]}`]({source})"
    head = f"Measured at commit `{report['commit'][:7]}` with `{report['toolchain']}`"
    if report.get("format", 1) == 1:
        # One metric per bench: `{"ir": N}`.
        metric = {"instructions": "instructions executed"}.get(report.get("metric"), report.get("metric", "value"))
        columns = [("ir", "Instructions")]
        intro = f"{head}, in {metric} (deterministic, so they compare exactly), from {file}."
    else:
        # Several metrics per bench: `{"<metric>": {"value", "spread"?}}`.
        names = sorted({m for b in report["benches"].values() for m in b})
        columns = [(m, BENCH_METRICS.get(m, f"`{m}`")) for m in names]
        notes = BENCH_METRIC_NOTES.get(name, {})
        intro = f"{head}, from {file}. " + " ".join(f"**{label}:** {notes[m]}" for m, label in columns if m in notes)
    lines = [
        intro,
        "",
        f'??? note "All {len(report["benches"])} benchmarks"',
        "",
        "    | Benchmark | " + " | ".join(label for _, label in columns) + " |",
        "    |---|" + "---:|" * len(columns),
    ]
    for bench, result in sorted(report["benches"].items()):
        cells = []
        for m, _ in columns:
            v = result.get(m)
            v = v.get("value") if isinstance(v, dict) else v
            cells.append("—" if v is None else f"{v:,}")
        lines.append(f"    | `{bench}` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def fuzz_table(name: str, report: dict | None) -> str:
    repo, rev, path = FUZZ[name]
    source = REPORT_URL.format(repo=repo, rev=rev or "main", path=path)
    if report is None:
        return not_published("fuzzing results", repo, rev, path)

    def number(n: int | None) -> str:
        return "—" if n is None else f"{n:,}"

    lines = [
        f"From the run of {report['date'][:10]} at runtime commit `{report['commit'][:7]}`, "
        f"with `{report['toolchain']}` ([run]({report['run']}), "
        f"[`{path.rsplit('/', 1)[-1]}`]({source})).",
    ]
    if report["targets"]:
        lines += [
            "",
            "| Target | Seconds | Executions | Corpus | Findings |",
            "|---|---:|---:|---:|---:|",
        ]
    for target, t in sorted(report["targets"].items()):
        findings = "didn't run" if t.get("error") else number(t["findings"])
        lines.append(
            f"| `{target}` | {number(t['seconds'])} | {number(t['executions'])} "
            f"| {number(t['corpus'])} | {findings} |"
        )
    prop = report.get("proptest")
    lines.append("")
    if prop is None:
        lines.append("This run had no long property-test run.")
    elif prop.get("error") or not prop["properties"]:
        lines.append(f"The property tests at {prop['cases']:,} cases didn't run.")
    else:
        failed = [p for p, verdict in sorted(prop["properties"].items()) if verdict != "pass"]
        n = len(prop["properties"])
        verdict = (
            "all pass"
            if not failed
            else f"{len(failed)} fail{'s' if len(failed) == 1 else ''}: " + ", ".join(f"`{p}`" for p in failed)
        )
        lines.append(f"Property tests: {n} properties at {prop['cases']:,} cases each, {verdict}.")
    return "\n".join(lines)


def render_reports(out: Path, rev: str, local: dict[str, dict[str, str]]) -> None:
    """Write each runtime's bench and fuzz sections to `out`, for the pages to
    include at build time."""
    out.mkdir(parents=True, exist_ok=True)
    for kind, known, render, flag in (
        ("bench", BENCHES, bench_table, "--bench"),
        ("fuzz", FUZZ, fuzz_table, "--fuzz"),
    ):
        for name, (repo, report_rev, path) in known.items():
            given = local[flag].get(name)
            report = (
                json.loads(Path(given).read_text(encoding="utf-8"))
                if given
                else fetch_report(repo, report_rev or rev, path)
            )
            try:
                body = render(name, report)
            except (KeyError, TypeError, ValueError) as error:
                print(f"::warning::{name}.{kind}: the report doesn't have the expected shape ({error!r})")
                body = render(name, None)
            target = out / f"{name}.{kind}.md"
            target.write_text(f"<!-- Rendered at build time by scripts/sync-language-support.py. -->\n\n{body}\n", encoding="utf-8")
            print(f"wrote {target.relative_to(ROOT)}")


def replace_section(text: str, page: Path, name: str, body: str, notice: str = NOTICE) -> str:
    """`text` of `page` with its `name` section set to `body`."""
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    i, j = text.find(start), text.find(end)
    if i < 0 or j < 0:
        sys.exit(f"error: {page.relative_to(ROOT)} has no {start} ... {end} section")
    return text[:i] + f"{start}\n{notice}\n\n{body}\n\n{end}" + text[j + len(end) :]


def page_for(name: str, section: str, what: str) -> Path:
    page = PAGES / f"{name}.md"
    if not page.exists():
        sys.exit(
            f"error: {what} `{name}` has no page - add {page.relative_to(ROOT)} "
            f"with a `<!-- {section}:start -->` / `<!-- {section}:end -->` section, and list it in mkdocs.yml"
        )
    return page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if a page is out of date")
    parser.add_argument(
        "--render-reports",
        nargs="?",
        const=GENERATED,
        type=Path,
        metavar="DIR",
        help=f"write the bench and fuzz sections for the site build (default: {GENERATED.relative_to(ROOT)}); "
        "never fails on a fetch",
    )
    parser.add_argument(
        "--generator",
        action="append",
        default=[],
        metavar="NAME=FILE",
        help="read generator NAME's features.json from FILE instead of fetching it (repeatable)",
    )
    parser.add_argument(
        "--generator-rev",
        default="main",
        help="revision of the generator repositories to fetch (default: main)",
    )
    parser.add_argument("--generator-features", type=Path, help="read the specification's catalog, codegen.json, from here")
    parser.add_argument("--runtime-features", type=Path, help="read the wire corpus's features.json from here")
    parser.add_argument(
        "--runtime-report",
        action="append",
        default=[],
        metavar="NAME=FILE",
        help="read runtime NAME's conformance report from FILE (repeatable)",
    )
    for flag, what in (
        ("--divergences", "known-divergences.json"),
        ("--bench", "benchmark report"),
        ("--fuzz", "fuzzing report"),
    ):
        parser.add_argument(
            flag, action="append", default=[], metavar="NAME=FILE", help=f"read runtime NAME's {what} from FILE (repeatable)"
        )
    parser.add_argument(
        "--runtime-rev",
        default="main",
        help="revision of the runtime repositories to fetch (default: main); reports on the "
        f"`{REPORTS_BRANCH}` branch are always fetched from it",
    )
    args = parser.parse_args()

    local_generators = dict(arg.split("=", 1) for arg in args.generator)
    for name in local_generators:
        if name not in GENERATORS:
            sys.exit(f"error: unknown generator `{name}` (known: {', '.join(GENERATORS)})")

    local_reports = dict(arg.split("=", 1) for arg in args.runtime_report)
    for name in local_reports:
        if name not in RUNTIMES:
            sys.exit(f"error: unknown runtime `{name}` (known: {', '.join(RUNTIMES)})")

    local = {}
    for flag, known, given in (
        ("--divergences", DIVERGENCES, args.divergences),
        ("--bench", BENCHES, args.bench),
        ("--fuzz", FUZZ, args.fuzz),
    ):
        local[flag] = dict(arg.split("=", 1) for arg in given)
        for name in local[flag]:
            if name not in known:
                sys.exit(f"error: unknown runtime `{name}` for {flag} (known: {', '.join(known)})")

    if args.render_reports:
        render_reports(args.render_reports, args.runtime_rev, local)
        return 0

    report = join_generators(
        read_json(args.generator_features, *CATALOG),
        {
            name: read_json(
                Path(local_generators[name]) if name in local_generators else None, repo, args.generator_rev, path
            )
            for name, (repo, path) in GENERATORS.items()
        }
    )
    corpus = read_json(args.runtime_features, CORPUS[0], args.runtime_rev, CORPUS[1])
    runtimes = {
        name: runtime_report(
            name, read_json(Path(local_reports[name]) if name in local_reports else None, repo, args.runtime_rev, path)
        )
        for name, (repo, path) in RUNTIMES.items()
    }

    def optional(flag: str, known: dict, name: str) -> dict | None:
        if name not in known:
            return None
        repo, rev, path = known[name]
        given = local[flag].get(name)
        return read_optional_json(Path(given) if given else None, repo, rev or args.runtime_rev, path)

    # Every page's wanted text, starting from what's on disk; a page gets
    # its code generation and runtime sections in turn.
    wanted: dict[Path, str] = {}

    def update(page: Path, section: str, body: str, notice: str = NOTICE) -> None:
        text = wanted.get(page) or page.read_text(encoding="utf-8")
        wanted[page] = replace_section(text, page, section, body, notice)

    index = PAGES / "index.md"
    update(index, "matrix", matrix(report))
    update(index, "runtime-matrix", runtime_matrix(corpus, runtimes), RUNTIME_NOTICE)
    for generator in report["generators"]:
        update(page_for(generator["name"], "codegen", "generator"), "codegen", language_table(report, generator))
    for name, runtime in runtimes.items():
        page = page_for(name, "runtime", "runtime")
        update(page, "runtime", runtime_table(corpus, runtime), RUNTIME_NOTICE)
        update(page, "divergences", divergences_table(name, optional("--divergences", DIVERGENCES, name)), VERIFY_NOTICE)

    stale = [(page, text) for page, text in wanted.items() if page.read_text(encoding="utf-8") != text]
    if not stale:
        print("language reference pages are up to date")
        return 0
    if args.check:
        for page, _ in stale:
            print(f"{page.relative_to(ROOT)} is out of date with the conformance results.")
        print("Run: python3 scripts/sync-language-support.py")
        return 1
    for page, text in stale:
        page.write_text(text, encoding="utf-8")
        print(f"updated {page.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
