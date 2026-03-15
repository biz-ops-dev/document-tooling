"""
Extract Markdown definition lists from source text or files.

This module is for parsing/editing source Markdown before publishing.
It does not render HTML.

Output shape for extracted definitions:
    dict[str, list[str]]
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from typing import Literal

from markdown_it import MarkdownIt
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.attrs import attrs_plugin, attrs_block_plugin


Scope = Literal["all", "exclude_vocabulary", "only_vocabulary"]


@lru_cache(maxsize=1)
def get_parser() -> MarkdownIt:
    """Return a minimal MarkdownIt parser with definition-list support."""
    return MarkdownIt("commonmark").use(deflist_plugin).use(attrs_plugin).use(attrs_block_plugin)


def read_text(source: str | Path) -> str:
    """Read UTF-8 text from a file path."""
    return Path(source).read_text(encoding="utf-8")


def select_text(markdown_text: str, scope: Scope = "all") -> str:
    """
    Select which parts of the Markdown to keep.

    scope:
    - "all": keep everything
    - "exclude_vocabulary": remove ```{vocabulary} fenced blocks
    - "only_vocabulary": keep only content inside ```{vocabulary} fenced blocks

    Notes:
    - This is a simple line-based scanner.
    - It assumes triple-backtick fences for vocabulary blocks.
    """
    if scope == "all":
        return markdown_text

    lines = markdown_text.splitlines(keepends=True)

    output: list[str] = []
    vocabulary_content: list[str] = []

    inside_vocabulary = False

    for line in lines:
        stripped = line.lstrip()

        if not inside_vocabulary:
            if stripped.startswith("```{vocabulary}") or stripped.startswith("``` {vocabulary}"):
                inside_vocabulary = True
                continue

            if scope == "exclude_vocabulary":
                output.append(line)

            continue

        if stripped.startswith("```"):
            inside_vocabulary = False
            continue

        if scope == "only_vocabulary":
            vocabulary_content.append(line)

    if scope == "only_vocabulary":
        return "".join(vocabulary_content)

    return "".join(output)


def iter_definitions(markdown_text: str) -> Iterable[tuple[str, str]]:
    """
    Yield (term, definition) pairs from definition lists in the Markdown.
    """
    tokens = get_parser().parse(markdown_text)
    current_term: str | None = None

    i = 0
    while i < len(tokens):
        token = tokens[i]

        if token.type == "dt_open":
            next_token = tokens[i + 1] if i + 1 < len(tokens) else None
            if next_token and next_token.type == "inline":
                current_term = next_token.content.strip()

        elif token.type == "dd_open" and current_term:
            j = i + 1
            while j < len(tokens) and tokens[j].type != "dt_open":
                if tokens[j].type == "inline":
                    definition = tokens[j].content.strip()
                    if definition:
                        yield current_term, definition
                j += 1
            i = j - 1

        i += 1


def extract_definitions(
    markdown_text: str,
    scope: Scope = "all",
    *,
    dedupe_definitions: bool = True,
) -> dict[str, list[str]]:
    """
    Extract definition-list content into:

        { "term": ["definition 1", "definition 2"], ... }
    """
    selected = select_text(markdown_text, scope=scope)

    glossary: dict[str, list[str]] = {}
    seen: dict[str, set[str]] = {}

    for term, definition in iter_definitions(selected):
        if term not in glossary:
            glossary[term] = []
            if dedupe_definitions:
                seen[term] = set()

        if dedupe_definitions:
            if definition in seen[term]:
                continue
            seen[term].add(definition)

        glossary[term].append(definition)

    return glossary


def extract_definition_list(markdown_text: str, scope: Scope = "all") -> str:
    """
    Extract only definition-list content and return it as normalized
    definition-list Markdown.

    Output format:

        Term
        : definition one
        : definition two
    """
    selected = select_text(markdown_text, scope=scope)
    tokens = get_parser().parse(selected)

    blocks: list[str] = []
    current_term: str | None = None
    current_definitions: list[str] = []

    def flush() -> None:
        nonlocal current_term, current_definitions

        if current_term and current_definitions:
            blocks.append(current_term)
            for definition in current_definitions:
                blocks.append(f": {definition}")
            blocks.append("")

        current_term = None
        current_definitions = []

    i = 0
    while i < len(tokens):
        token = tokens[i]

        if token.type == "dt_open":
            flush()
            next_token = tokens[i + 1] if i + 1 < len(tokens) else None
            if next_token and next_token.type == "inline":
                current_term = next_token.content.strip()

        elif token.type == "dd_open" and current_term:
            j = i + 1
            while j < len(tokens) and tokens[j].type != "dt_open":
                if tokens[j].type == "inline":
                    content = tokens[j].content.strip()
                    if content:
                        current_definitions.append(content)
                j += 1
            i = j - 1

        i += 1

    flush()

    if not blocks:
        return ""

    return "\n".join(blocks).strip() + "\n"


def extract_definitions_from_file(
    source: str | Path,
    *,
    scope: Scope = "all",
    dedupe_definitions: bool = True,
) -> dict[str, list[str]]:
    """Read a file and extract definitions."""
    markdown_text = read_text(source)
    return extract_definitions(
        markdown_text,
        scope=scope,
        dedupe_definitions=dedupe_definitions,
    )


def extract_definition_list_from_file(
    source: str | Path,
    *,
    scope: Scope = "all",
) -> str:
    """Read a file and extract normalized definition-list Markdown."""
    markdown_text = read_text(source)
    return extract_definition_list(markdown_text, scope=scope)


if __name__ == "__main__":
    file = '/Users/alexandercarnevale/repos/docU/tooling/tests/glossary_with_attr_list.md'
    file_text = Path(file).read_text()
    #definnitions = extract_definitions(Path(file).read_text())
    #print('hi ... here are the definitions')
    #print(definnitions)
    #print(read_text(file))
    p = get_parser()
    print(p.render(file_text))


