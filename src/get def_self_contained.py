"""

self contained file to 
- get vocabulary terms from file
- write them to yaml with schema incuded
- write to flashcards with side 1, side 2
- comes from vocabulary repository

future
- accept folders
- identify / process duplicates
- add priority to terms in schema



output shape: dict[str, list[str]
  - live here or elsewhere?


"""
from collections.abc import Iterable
from functools import lru_cache
from typing import Literal
from pathlib import Path


from markdown_it import MarkdownIt
from mdit_py_plugins.deflist import deflist_plugin

Scope = Literal["all", "exclude_vocabulary", "only_vocabulary"]

@lru_cache(maxsize=1)
def _md_parser() -> MarkdownIt:
  """
  Minimal parser for definition lists.
  """
  return MarkdownIt("commonmark").use(deflist_plugin)


def select_text(markdown_input: str, scope: Scope = "all") -> str:
  """
  Select which parts of the markdown to include before extracting definition lists.

  - "all": include everything
  - "exclude_vocabulary": remove fenced blocks that start with ```{vocabulary}
  - "only_vocabulary": keep ONLY content inside fenced blocks that start with ```{vocabulary}

  Notes:
  - This is a simple line-based fence scanner (not a full MyST parser).
  - It assumes fences open/close with triple backticks.
  """
  if scope == "all":
    return markdown_input

  lines = markdown_input.splitlines(keepends=True)

  out: list[str] = []
  vocab_only: list[str] = []

  inside_vocab = False
  fence_marker: str | None = None  # "```" or "~~~~" (future-proof)

  i = 0
  while i < len(lines):
    line = lines[i]
    stripped = line.lstrip()

    # Detect fence open
    if not inside_vocab:
      if stripped.startswith("```{vocabulary}") or stripped.startswith("``` {vocabulary}"):
        inside_vocab = True
        fence_marker = "```"
        # Do not include the opening fence line itself (content-only)
        i += 1
        continue

      # If excluding vocab blocks, we just pass through everything else.
      if scope == "exclude_vocabulary":
        out.append(line)

      i += 1
      continue

    # inside vocab block: detect closing fence
    if fence_marker and stripped.startswith(fence_marker):
      inside_vocab = False
      fence_marker = None
      # Do not include the closing fence line
      i += 1
      continue

    # Collect content inside vocab
    if scope == "only_vocabulary":
      vocab_only.append(line)
    # else scope == "exclude_vocabulary": skip lines inside the block
    i += 1

  if scope == "only_vocabulary":
    return "".join(vocab_only)

  return "".join(out)


def _iter_dt_dd_items(markdown_input: str) -> Iterable[tuple[str, str]]:
  """
  Yield (term, definition) pairs from ALL definition lists found in the input.

  note: this is an iterator API

  extract_pairs_dt_dd() just consumes the iterator and aggregates into dict.

  That gives you both:

  batch mode now
  incremental “one at a time” mode later
  """
  tokens = _md_parser().parse(markdown_input)

  current_term: str | None = None

  i = 0
  while i < len(tokens):
    t = tokens[i]

    if t.type == "dt_open":
      next_token = tokens[i + 1] if i + 1 < len(tokens) else None
      if next_token and next_token.type == "inline":
        current_term = next_token.content.strip()

    elif t.type == "dd_open" and current_term:
      j = i + 1
      while j < len(tokens) and tokens[j].type != "dt_open":
        if tokens[j].type == "inline":
          definition = tokens[j].content.strip()
          if definition:
            yield (current_term, definition)
        j += 1
      i = j - 1

    i += 1


def extract_pairs_dt_dd(
  markdown_input: str,
  scope: Scope = "all",
  *,
  dedupe_definitions: bool = True,
) -> dict[str, list[str]]:
  """
  Extract <dt>/<dd> pairs from Markdown definition lists into:

    { "term": ["def1", "def2", ...], ... }

  Scope controls whether we include/exclude ```{vocabulary} ... ``` blocks.

  Duplicate policy:
  - Terms are NOT deduped (multiple occurrences merge into the same key).
  - Definitions ARE optionally deduped per term (exact string match only).
    (This is on by default per your preference.)

  This module does not format/normalize text. Do that later during transformation.
  """
  selected = select_text(markdown_input, scope=scope)

  glossary: dict[str, list[str]] = {}
  seen_defs: dict[str, set[str]] = {}

  for term, definition in _iter_dt_dd_items(selected):
    if term not in glossary:
      glossary[term] = []
      if dedupe_definitions:
        seen_defs[term] = set()

    if not dedupe_definitions:
      glossary[term].append(definition)
      continue

    if definition in seen_defs[term]:
      continue

    glossary[term].append(definition)
    seen_defs[term].add(definition)

  return glossary


def extract_definition_list_dl(markdown_input: str, scope: Scope = "all") -> str:
  """
  Extract ONLY definition-list content from markdown and return it as
  a standalone definition-list markdown string.

  This is intended to be fed back into extract_pairs_dt_dd() later.

  Output (normalized):
    Term
    : definition line 1
    : definition line 2

  Duplicate policy here:
  - We preserve duplicates as encountered in the DL text.
  - If you want dedupe behavior, do it via extract_pairs_dt_dd().
  """
  selected = select_text(markdown_input, scope=scope)

  blocks: list[str] = []
  current_term: str | None = None
  current_defs: list[str] = []

  def flush() -> None:
    nonlocal current_term, current_defs
    if current_term and current_defs:
      blocks.append(current_term)
      for d in current_defs:
        blocks.append(f": {d}")
      blocks.append("")  # blank line between entries
    current_term = None
    current_defs = []

  tokens = _md_parser().parse(selected)

  i = 0
  while i < len(tokens):
    t = tokens[i]

    if t.type == "dt_open":
      flush()
      next_token = tokens[i + 1] if i + 1 < len(tokens) else None
      if next_token and next_token.type == "inline":
        current_term = next_token.content.strip()

    elif t.type == "dd_open" and current_term:
      j = i + 1
      while j < len(tokens) and tokens[j].type != "dt_open":
        if tokens[j].type == "inline":
          content = tokens[j].content.strip()
          if content:
            current_defs.append(content)
        j += 1
      i = j - 1

    i += 1

  flush()

  if not blocks:
    return ""

  return "\n".join(blocks).strip() + "\n"


class CommonmarkExtractor:
  """
  Thin wrapper around the module-level functions.
  """

  def __init__(self, markdown_input: str):
    self._input = markdown_input

  def select_text(self, scope: Scope = "all") -> str:
    return select_text(self._input, scope=scope)

  def extract_definition_list(self, scope: Scope = "all") -> str:
    return extract_definition_list_dl(self._input, scope=scope)

  def extract_pairs(
    self,
    scope: Scope = "all",
    *,
    dedupe_definitions: bool = True,
  ) -> dict[str, list[str]]:
    return extract_pairs_dt_dd(
      self._input,
      scope=scope,
      dedupe_definitions=dedupe_definitions,
    )


def extract_pairs_from_source(
    source: str | Path,
    *,
    scope: Scope = "all",
    dedupe_definitions: bool = True,
) -> dict[str, list[str]]:
    text = read_text(source)
    return extract_pairs_dt_dd(text, scope=scope, dedupe_definitions=dedupe_definitions)


def extract_dl_from_source(source: str | Path, *, scope: Scope = "all") -> str:
    text = read_text(source)
    return extract_definition_list_dl(text, scope=scope)


###
# YAML Information
###

# src/export/to_yaml.py

"write file"

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
from collections.abc import Mapping, Sequence

import yaml


Glossary = Mapping[str, Sequence[str]]


@dataclass(frozen=True, slots=True)
class SchemaV1Options:
  schema_version: int = 1
  set_id: str = ""
  title: str = ""
  source: str = ""

  # NEW: schema style for term content
  # - "bucket": put unlabeled defs in definition: [] and labeled defs in their own keys
  # - "join": join everything into a single multiline definition string (old style)
  term_content_style: str = "bucket"

  # Labels we will bucket into their own YAML fields.
  # These should match your canonical labels produced during formatting.
  bucket_labels: tuple[str, ...] = (
    "construction",
    "formula",
    "purpose",
    "examples",
    "notes",
    "related",
    "opposites",
    "people",
  )

  # If label not in bucket_labels:
  # - "definition": treat as unlabeled definition text (keep label inline)
  # - "notes": append into notes list as "label: body"
  unknown_label_policy: str = "notes"

  omit_empty: bool = True

  include_term_metadata: bool = False
  created: str | None = None
  updated: str | None = None



_slug_re = re.compile(r"[^a-z0-9]+")


def _slugify_id(text: str) -> str:
  s = text.strip().lower()
  s = _slug_re.sub("-", s).strip("-")
  return s or "untitled"


def _prune_empty(value):
  """
  Remove empty keys recursively for clean YAML diffs.

  Empties:
    - None
    - ""
    - []
    - {}
  """
  if isinstance(value, dict):
    out = {}
    for k, v in value.items():
      v2 = _prune_empty(v)
      if v2 is None:
        continue
      if v2 == "":
        continue
      if v2 == []:
        continue
      if v2 == {}:
        continue
      out[k] = v2
    return out

  if isinstance(value, list):
    out_list = []
    for item in value:
      item2 = _prune_empty(item)
      if item2 is None:
        continue
      if item2 == "":
        continue
      if item2 == []:
        continue
      if item2 == {}:
        continue
      out_list.append(item2)
    return out_list

  return value


class _LiteralBlockDumper(yaml.SafeDumper):
  """
  YAML dumper that writes multiline strings using literal block scalars (|).
  """

  def represent_str(self, data: str):
    style = "|" if "\n" in data else None
    return self.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_LiteralBlockDumper.add_representer(str, _LiteralBlockDumper.represent_str)


def build_schema_v1_model(glossary: Glossary, *, options: SchemaV1Options) -> dict:
  """
  Convert {term: [defs]} into your schema_version: 1 model:
    schema_version, set_id, title, source, terms: [ ... ]
  """
  set_id = options.set_id or date.today().isoformat()

  created = options.created or date.today().isoformat()
  updated = options.updated or created

  terms_out: list[dict] = []
  used_ids: set[str] = set()

  for term, defs in glossary.items():
    term_id = _slugify_id(term)

    # Ensure uniqueness inside this file
    if term_id in used_ids:
      n = 2
      candidate = f"{term_id}-{n}"
      while candidate in used_ids:
        n += 1
        candidate = f"{term_id}-{n}"
      term_id = candidate
    used_ids.add(term_id)

    defs_list = [str(d).strip() for d in defs if str(d).strip()]

    entry: dict = {
      "id": term_id,
      "term": term,
      "side": '1',
    }

    if not defs_list:
      entry["definition"] = []
    elif options.term_content_style == "join":
      # legacy mode: one block scalar
      entry["definition"] = "\n".join(defs_list)
    else:
      # bucket mode (your desired output)
      buckets = _bucketize_definitions(
        defs_list,
        bucket_labels=options.bucket_labels,
        unknown_label_policy=options.unknown_label_policy,
      )

      # Merge buckets into entry
      # Always include definition list (even if empty, pruning may remove it)
      for k, v in buckets.items():
        entry[k] = v

    if options.include_term_metadata:
      entry["metadata"] = {"created": created, "updated": updated}

    terms_out.append(entry)

  model = {
    "schema_version": options.schema_version,
    "set_id": set_id,
    "title": options.title,
    "source": options.source,
    "terms": terms_out,
  }

  if options.omit_empty:
    model = _prune_empty(model)

  return model


def write_yaml(
  glossary: Glossary,
  *,
  path: str | Path,
  options: SchemaV1Options,
) -> Path:
  """
  Write schema v1 YAML to disk.

  - Uses block scalars (|) for any multiline string.
  - sort_keys=False to preserve insertion order for cleaner diffs.
  - allow_unicode=True so emojis are preserved.
  """
  out_path = Path(path)
  if out_path.suffix.lower() not in {".yaml", ".yml"}:
    out_path = out_path.with_suffix(".yaml")

  model = build_schema_v1_model(glossary, options=options)

  text = yaml.dump(
    model,
    Dumper=_LiteralBlockDumper,
    sort_keys=False,
    allow_unicode=True,
    default_flow_style=False,
    width=88,
  )

  out_path.parent.mkdir(parents=True, exist_ok=True)
  out_path.write_text(text, encoding="utf-8")
  return out_path

def _split_canonical_label(line: str) -> tuple[str | None, str]:
  """
  Split 'label: body' into ('label', 'body').

  IMPORTANT:
  - We only treat it as labeled if there's a ':' and the left side is "label-like".
  - This is intentionally conservative.
  """
  s = line.strip()
  if ":" not in s:
    return None, s
  head, body = s.split(":", 1)
  head = head.strip()
  body = body.strip()
  if not head or not body:
    return None, s
  return head, body


def _bucketize_definitions(
  defs_list: list[str],
  *,
  bucket_labels: tuple[str, ...],
  unknown_label_policy: str,
) -> dict:
  """
  Turn a list of definition strings into a dict like:

    {
      "definition": [...],
      "construction": [...],
      "formula": [...],
      "purpose": [...],
      "notes": [...]
    }
  """
  allowed = {b.casefold(): b for b in bucket_labels}
  out: dict[str, list[str]] = {"definition": []}

  for d in defs_list:
    label, body = _split_canonical_label(d)

    if label is None:
      out["definition"].append(d)
      continue

    key = allowed.get(label.casefold())

    if key is not None:
      out.setdefault(key, []).append(body)
      continue

    # Unknown label behavior
    if unknown_label_policy == "definition":
      out["definition"].append(d)  # keep inline "label: body"
    else:
      out.setdefault("notes", []).append(f"{label}: {body}")

  return out

### 
# Flashcards complex
###
import csv

fields = """
Text 1	Text 2	Text 3	Text 4	Text 5	Category 1	Sound 1	Sound 2	Picture 1	Extra Info	Wrong Answer 1	Wrong Answer 2	Wrong Answer 3	Statistics 1
"""

import csv
import yaml
import argparse
from pathlib import Path

def parse_side(value):
  """
  Accepts: '1', '2', '1,2', '1 2', ['1','2'], etc.
  Returns a set like {'1','2'}
  """
  if isinstance(value, list):
    return {str(v) for v in value}

  if isinstance(value, str):
    value = value.replace(",", " ")
    return {v.strip() for v in value.split() if v.strip()}

  return set()


def build_rows(data):
  rows = []

  for item in data.get("terms", []):
    term = item.get("term", "").strip()
    definition = item.get("definition", [])
    side = parse_side(item.get("side", ""))

    if not term or not definition:
      continue

    first_def = definition[0].strip()

    if "1" in side:
      rows.append((term, first_def))

    if "2" in side:
      rows.append((first_def, term))

  return rows

def write_flashcard (input_path, output_path):
  input_path = Path(input_path)
  output_path = Path(output_path)
  with open(input_path, "r") as f:
    data = yaml.safe_load(f)
    rows = build_rows(data)
  with open(output_path, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["Text 1", "Text 2"])
    writer.writerows(rows)
  return


"""
# for command line tool
def main():
  parser = argparse.ArgumentParser()
  parser.add_argument("input_yaml", help="Input YAML file")
  parser.add_argument("output_csv", help="Output CSV file")
  args = parser.parse_args()

  input_path = Path(args.input_yaml)
  output_path = Path(args.output_csv)

  with open(input_path, "r") as f:
    data = yaml.safe_load(f)

  rows = build_rows(data)

  with open(output_path, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["Text 1", "Text 2"])
    writer.writerows(rows)
"""

###
# Flashcards simple
###


if __name__ == '__main__':

  # Extract all dt/dl from file
  file = ['/Users/alexandercarnevale/repos/docU/tooling/tests/several_glossaries.md', '/Users/alexandercarnevale/repos/docU/tooling/tests/plain_glossary.md']
  all_text = ""

  for f in file:
    file_text = Path(f).read_text()
    all_text += file_text

  print(all_text)
  glossary:dict = extract_pairs_dt_dd(all_text)
  # sort the glossary
  glossary:dict = dict(sorted(glossary.items()))
  print(glossary)


  # Export to yaml
  # Uses functions write_yaml, SchemaV1Options

  opts = SchemaV1Options(
    set_id="test-of-a-quiz",
    title="test-of-a-quiz",
    source="Personal notes",
    #multi_def_strategy="first",
    omit_empty=True,
    include_term_metadata=True,
    created="blanc",
    updated="blanc",
    )
  
  yaml_path = '/Users/alexandercarnevale/Library/CloudStorage/OneDrive-Personal/test-temp/temp/quiz/test.yaml'
  
  write_yaml(glossary, path=yaml_path, options=opts)

  flashcard_path = '/Users/alexandercarnevale/Library/CloudStorage/OneDrive-Personal/test-temp/temp/quiz/test.csv'

  write_flashcard(yaml_path, flashcard_path)
  