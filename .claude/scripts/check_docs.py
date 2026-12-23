"""Check what the docs name against the working tree: links, paths, code names and size caps.

Dev tool, run at the end of every task that touched docs. It reads files only. Run:

    .venv/bin/python .claude/scripts/check_docs.py

Kinds of hit (fenced code blocks are not read):
- LINK-FILE, LINK-ANCHOR: a markdown link to a missing file or heading;
- PATH, MEMBER: a file named in a code span that does not exist, or `file.py::name` without it;
- DOTTED: `a.b` that neither the config schemas (use case and environment file) nor the modules
  have; DOTCALL: `a.b(` that no code defines; FIELD: `a.b` on another object, with a word that no
  code uses;
- CALL, SNAKE: `some_name(` that no code defines, `some_name` that no code uses;
- CAP: a component doc, one of its levels or `CLAUDE.md` over its line cap.

`check_docs_known.txt` beside this file holds the accepted hits, one `KIND<TAB>token` per line under
a `#` line that says why. A known hit does not fail; an entry that no longer hits is printed as
stale, to be deleted. A wrong doc is corrected, never accepted there.
"""

import ast
import re
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import get_args, get_origin
from urllib.parse import unquote

from pydantic import BaseModel

from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import EnvironmentConfig

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "src/core_modelling"
KNOWN_FILE = Path(__file__).with_name("check_docs_known.txt")
CODE_DIRS = (PKG, ROOT / "synthetic/src", ROOT / "tests")
PATH_BASES = (ROOT, PKG, ROOT / "synthetic/src", ROOT / "synthetic/src/synthetic", ROOT / "docs")
PATH_BASES += (ROOT / "tests",)
SCOPE = ("README.md", "CLAUDE.md", "tests/README.md", "notebooks/README.md", "conf/base/README.md")
SCOPE += ("data/README.md", "docs/**/*.md", ".claude/agents/*.md", ".claude/skills/*/SKILL.md")
SCOPE += (".claude/commands/*.md",)

PATH_ENDINGS = (".py", ".md", ".yml", ".ipynb", ".json", ".parquet")
FILE_ENDINGS = (*PATH_ENDINGS, ".html", ".txt", ".cbm", ".sh", ".toml")
FOLDERS = ("src/", "docs/", "tests/", "conf/base/", "notebooks/", "synthetic/", ".claude/")
NOT_IN_REPO = ("legacy/", "data/", "conf/local/", "http", "/", "~", "hdfs:")
LIBRARIES = set(
    "pandas pd pyspark sklearn flaml plotly numpy np scipy spark F go lightgbm xgboost catboost "
    "shap joblib yaml pydantic pytest os sys pathlib pickle logging json optuna matplotlib "
    "pyarrow px".split()
)

FILE_CAP, CLAUDE_CAP = 600, 480
LEVEL_CAPS = {"## Level 1: Summary": 40, "## Level 2: How it fits together": 120}

Hit = tuple[str, str]  # (kind, token)


@dataclass
class Names:
    """What the code has: every name, the names per module, every word, the dotted strings the
    package writes (the findings, `leakage.too_strong`) and the config sections."""

    defined: set[str]
    per_module: dict[str, set[str]]
    words: set[str]
    strings: set[str]
    sections: dict[str, list[object]]


def split_fences(text: str) -> list[tuple[int, str]]:
    """The lines outside fenced code blocks, with their 1-based numbers."""
    out, fence = [], None
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r"\s*(`{3,}|~{3,})", line)
        if fence:
            if match and match.group(1).startswith(fence):
                fence = None
        elif match:
            fence = match.group(1)
        else:
            out.append((number, line))
    return out


def join_paragraphs(lines: list[tuple[int, str]]) -> list[tuple[str, list[int]]]:
    """Join wrapped lines, so a span or link across a line break is seen; each paragraph comes
    with the line number of every character."""
    out, text, numbers = [], "", []
    for number, line in lines:
        starts_block = not line.strip() or re.match(r"\s*([-*+] |\d+\. |#|\|)", line)
        if starts_block and text:
            out.append((text, numbers))
            text, numbers = "", []
        if line.strip():
            text += line.strip() + " "
            numbers += [number] * (len(text) - len(numbers))
    return [*out, (text, numbers)] if text else out


def heading_anchors(path: Path) -> set[str]:
    """The GitHub anchors of a markdown file."""
    seen, out, text = Counter(), set(), path.read_text()
    for _, line in split_fences(text):
        match = re.match(r"\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
        if match:
            head = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", match.group(1))
            slug = re.sub(r"[^\w\- ]", "", head.strip().lower()).replace(" ", "-")
            out.add(f"{slug}-{seen[slug]}" if seen[slug] else slug)
            seen[slug] += 1
    return out | set(re.findall(r'<a\s+(?:name|id)="([^"]+)"', text))


def names_in(tree: ast.AST) -> Iterator[str]:
    """The functions, classes, assigned names and attributes, and imports of one module."""
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            yield node.name
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            yield node.id
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            yield node.attr
        elif isinstance(node, ast.alias):
            yield (node.asname or node.name).split(".")[-1]


def field_types(annotation: object) -> list[object]:
    """The models and dicts inside a field's annotation (`list[Step] | None` gives `Step`)."""
    if annotation is dict or get_origin(annotation) is dict:
        return [dict]
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return [annotation]
    return [found for arg in get_args(annotation) for found in field_types(arg)]


def config_sections(model: type[BaseModel]) -> dict[str, list[object]]:
    """Every field at any depth that holds a model or a dict, by its name: a doc writes
    `training.selection.protect` and, inside its own section, `selection.protect`."""
    sections: dict[str, list[object]] = {}
    for name, field in model.model_fields.items():
        for kind in field_types(field.annotation):
            sections.setdefault(name, []).append(kind)
            nested = {} if kind is dict else config_sections(kind)
            for inner, kinds in nested.items():
                sections.setdefault(inner, []).extend(kinds)
    return sections


def has_path(kinds: list[object], parts: list[str]) -> bool:
    """Whether a config path goes on through `parts` below one of these types; a dict's keys
    are free."""
    if not parts or dict in kinds:
        return True
    fields = [kind.model_fields[parts[0]] for kind in kinds if parts[0] in kind.model_fields]
    return any(has_path(field_types(field.annotation), parts[1:]) for field in fields)


def collect_names() -> Names:
    """Read the package, the synthetic package, the tests and the two config schemas."""
    names = Names(set(), {}, set(), set(), config_sections(UseCaseConfig))
    for section, kinds in config_sections(EnvironmentConfig).items():
        names.sections.setdefault(section, []).extend(kinds)
    for file in (f for folder in CODE_DIRS for f in folder.rglob("*.py")):
        source = file.read_text()
        found = set(names_in(ast.parse(source)))
        names.words.update(re.findall(r"[A-Za-z_]\w*", source))
        names.defined |= found
        if file.is_relative_to(PKG):
            names.strings.update(re.findall(r'"(\w+(?:\.\w+)+)"', source))
        module = file.parent if file.name == "__init__.py" else file.with_suffix("")
        names.per_module.setdefault(module.name, set()).update(found)
        names.per_module.setdefault(module.parent.name, set()).add(module.name)
    return names


def find_file(path: str, doc: Path) -> Path | None:
    """The file a doc means: from the root, a package, the doc's own folder, or by bare name."""
    found = [base / path for base in (*PATH_BASES, doc.parent) if (base / path).exists()]
    if not found and "/" not in path:
        found = [f for base in (*CODE_DIRS, ROOT / ".claude") for f in base.rglob(path)]
    return found[0] if found else None


def check_paths(span: str, doc: Path, counts: Counter) -> Iterator[Hit]:
    """The files a code span names, and the `::name` inside them."""
    for word in span.split():
        token = word.lstrip(",;:()[]'\"").rstrip(",;:.()[]'\"")
        path, _, member = token.partition("::")
        path = re.sub(r":\d+(-\d+)?$", "", path)
        in_folder = path.endswith(PATH_ENDINGS) or (path.startswith(FOLDERS) and path[-1] == "/")
        if not ("/" in path and in_folder or re.fullmatch(r"\w+\.py", path)):
            continue
        if re.search(r"[<>*{}$…]|\.\.\.", path) or path.startswith(NOT_IN_REPO):
            continue
        counts["paths"] += 1
        file = find_file(path, doc)
        if file is None:
            yield "PATH", token
        elif member:
            name = re.split(r"[(\[.]", member)[0]
            if not re.search(rf"(def|class) {name}\b|^\s*{name}\s*[:=]", file.read_text(), re.M):
                yield "MEMBER", token


def check_dotted(dotted: str, is_call: bool, names: Names) -> Hit | None:
    """One `a.b.c`: a config path first, then a module's name, then any other object's."""
    parts = dotted.removeprefix("core_modelling.").removeprefix("cfg.").split(".")
    if has_path(names.sections.get(parts[0], [BaseModel]), parts[1:]) or dotted in names.strings:
        return None
    if parts[0] in LIBRARIES or (f".{parts[-1]}" in FILE_ENDINGS and not is_call):
        return None
    modules = [i for i, part in enumerate(parts[:-1]) if part in names.per_module]
    if modules:
        module, name = parts[modules[-1]], parts[modules[-1] + 1]
        return None if name in names.per_module[module] else ("DOTTED", dotted)
    if parts[0] in names.sections:
        return "DOTTED", dotted
    if is_call:
        return None if parts[-1] in names.defined else ("DOTCALL", f"{dotted}(")
    unknown = "_" in dotted and not names.words.issuperset(parts)
    return ("FIELD", dotted) if unknown else None


def check_names(span: str, names: Names, counts: Counter) -> Iterator[Hit]:
    """The dotted names, the calls and the single snake_case name of a code span."""
    for match in re.finditer(r"(?<![\w./-])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)(\()?", span):
        counts["names"] += 1
        hit = check_dotted(match.group(1), bool(match.group(2)), names)
        if hit:
            yield hit
    for name in re.findall(r"(?<![\w.])([A-Za-z_]\w*)\(", span):
        if "_" in name:
            counts["names"] += 1
            if name not in names.defined:
                yield "CALL", f"{name}("
    if re.fullmatch(r"_?[a-z][a-z0-9]*(_[a-z0-9]+)+|_[a-z]\w*", span):
        counts["names"] += 1
        if span not in names.words:
            yield "SNAKE", span


def check_span(span: str, doc: Path, names: Names, counts: Counter) -> Iterator[Hit]:
    """Every check on one code span."""
    yield from check_paths(span, doc, counts)
    yield from check_names(span, names, counts)


def check_link(target: str, doc: Path, counts: Counter) -> Hit | None:
    """One relative link: the file exists, and so does the heading in it."""
    if re.match(r"[a-z]+:", target):
        return None
    counts["links"] += 1
    path, _, anchor = target.partition("#")
    file = doc.parent / unquote(path) if path else doc
    if not file.exists():
        return "LINK-FILE", target
    if anchor and file.suffix == ".md":
        counts["anchors"] += 1
        if unquote(anchor) not in heading_anchors(file):
            return "LINK-ANCHOR", target
    return None


def check_text(
    text: str, doc: Path, names: Names, counts: Counter
) -> Iterator[tuple[int, str, str]]:
    """Every hit of a markdown text as (line, kind, token)."""
    for paragraph, numbers in join_paragraphs(split_fences(text)):
        masked = paragraph  # code spans blanked out: a link inside one is not a link
        for span in re.finditer(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", paragraph):
            start, end = span.span(2)
            masked = masked[:start] + "x" * (end - start) + masked[end:]
            for hit in check_span(span.group(2).strip(), doc, names, counts):
                yield numbers[span.start()], *hit
        for link in re.finditer(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", masked):
            hit = check_link(paragraph[link.start(1) : link.end(1)], doc, counts)
            if hit:
                yield numbers[link.start()], *hit


def check_caps(text: str, rel: str) -> Iterator[tuple[int, str, str]]:
    """The line caps of `CLAUDE.md` and of a component doc: the file, Level 1 and Level 2."""
    lines = text.splitlines()
    is_component = rel.startswith("docs/components/") and not rel.endswith("/README.md")
    cap = CLAUDE_CAP if rel == "CLAUDE.md" else FILE_CAP if is_component else None
    if cap and len(lines) > cap:
        yield 1, "CAP", f"{rel} file {len(lines)} > {cap}"
    if not is_component:
        return
    headings = [i for i, line in enumerate(lines) if line.startswith("## ")] + [len(lines)]
    for start, end in zip(headings, headings[1:], strict=False):
        level_cap = LEVEL_CAPS.get(lines[start].strip())
        count = len("\n".join(lines[start + 1 : end]).strip().splitlines())
        if level_cap and count > level_cap:
            yield start + 1, "CAP", f"{rel} {lines[start][3:10]} {count} > {level_cap}"


def main() -> int:
    """Check every doc in scope and print the hits that are not known; 1 when there is one."""
    names, counts = collect_names(), Counter()
    known_lines = KNOWN_FILE.read_text().splitlines()
    known = {tuple(line.split("\t")) for line in known_lines if line and line[0] != "#"}
    seen: set[Hit] = set()
    for doc in (f for pattern in SCOPE for f in sorted(ROOT.glob(pattern))):
        rel, text = str(doc.relative_to(ROOT)), doc.read_text()
        for line, kind, token in [*check_text(text, doc, names, counts), *check_caps(text, rel)]:
            seen.add((kind, token))
            accepted = (kind, token) in known
            counts["known" if accepted else "hits"] += 1
            if not accepted:
                print(f"{kind}\t{rel}:{line}\t{token}")
    stale = sorted(known - seen)
    for entry in stale:
        print("STALE", *entry, sep="\t")
    checked = ", ".join(f"{counts[kind]} {kind}" for kind in ("links", "anchors", "paths", "names"))
    print(f"checked {checked}: {counts['hits']} hits, {counts['known']} known, {len(stale)} stale")
    return 1 if counts["hits"] else 0


if __name__ == "__main__":
    sys.exit(main())
