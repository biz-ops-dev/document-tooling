from dataclasses import dataclass, field
import re
from pathlib import Path


def import_glossary(path: str | Path) -> Glossary:
    text = Path(path).read_text()
    return parse_glossary(text)


@dataclass
class Definition:
    text: str
    attrs: dict[str, object] = field(default_factory=dict)


@dataclass
class GlossaryTerm:
    term: str
    definitions: list[Definition] = field(default_factory=list)
    term_attrs: dict[str, object] = field(default_factory=dict)


@dataclass
class Glossary:
    terms: list[GlossaryTerm] = field(default_factory=list)

    def add_term(
        self,
        term_text: str,
        definitions: list[str] | None = None,
        *,
        term_attrs: dict[str, object] | None = None,
    ) -> None:
        new_term = GlossaryTerm(
            term=term_text,
            definitions=[
                Definition(text=d) for d in (definitions or [])
            ],
            term_attrs=term_attrs or {},
        )
        self.terms.append(new_term)

    def remove_term(self, term_text: str) -> None:
        self.terms = [term for term in self.terms if term.term != term_text]

    def find_term(self, term_text: str) -> GlossaryTerm | None:
        for term in self.terms:
            if term.term == term_text:
                return term
        return None

    def sort_terms(self) -> None:
        self.terms.sort(key=lambda t: t.term.lower())


def format_attrs(attrs: dict[str, object]) -> str:
    if not attrs:
        return ""

    parts: list[str] = []

    if "id" in attrs and attrs["id"]:
        parts.append(f'#{attrs["id"]}')

    classes = attrs.get("class", [])
    if isinstance(classes, str):
        classes = [classes]

    for cls in classes:
        parts.append(f".{cls}")

    return "{: " + " ".join(parts) + "}" if parts else ""


def render_glossary(glossary: Glossary) -> str:
    lines: list[str] = []

    for term in glossary.terms:
        term_line = term.term
        term_attr_text = format_attrs(term.term_attrs)
        if term_attr_text:
            term_line += f" {term_attr_text}"
        lines.append(term_line)

        for definition in term.definitions:
            lines.append(f": {definition.text}")
            def_attr_text = format_attrs(definition.attrs)
            if def_attr_text:
                lines.append(def_attr_text)

        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def parse_attrs(attr_line: str) -> dict[str, object]:
    attrs = {}

    items = re.findall(r"[#.][\w\-]+", attr_line)

    for item in items:
        if item.startswith("#"):
            attrs["id"] = item[1:]

        elif item.startswith("."):
            attrs.setdefault("class", []).append(item[1:])

    return attrs


def parse_glossary(text: str) -> Glossary:
    """Intended to parse a DL list"""

    glossary = Glossary()

    lines = text.splitlines()

    current_term = None
    current_def = None

    for line in lines:

        stripped = line.strip()

        if not stripped:
            continue

        # attribute line
        if stripped.startswith("{:"):
            attrs = parse_attrs(stripped)

            if current_def:
                current_def.attrs = attrs
            elif current_term:
                current_term.term_attrs = attrs

            continue

        # definition
        if stripped.startswith(":"):
            definition_text = stripped[1:].strip()

            current_def = Definition(definition_text)
            current_term.definitions.append(current_def)

            continue

        # new term
        current_term = GlossaryTerm(stripped)
        glossary.add_term(current_term)

        current_def = None

    return glossary

if __name__ == '__main__':
    file_path = '/Users/alexandercarnevale/repos/docU/tooling/tests/several_glossaries.md'
    print(import_glossary(file_path))