# Outline adapters: tree-sitter and Markdown headings

Status: approved 2026-12-10 (the builder asked for the implementation plan)

Phase 1, Task 6 of the
[plan](../plans/2026-12-07-phase-1-foundation-and-baseline.md). Terms are
defined in [CONTEXT.md](../../../CONTEXT.md).

## Intent

Task 5 built Chunking in the domain (`orgsight.ingestion.chunking`).
`chunk_document` asks a `CodeOutline` for a file's sections, makes one Chunk
per section and one more from the leftover lines. So far the only
`CodeOutline` is a test fake. This task plugs in the real ones: tree-sitter
for code, markdown-it for Markdown
([ADR 0006](../../adr/0006-source-aware-chunking-with-tree-sitter.md)).

Without them every file is cut at line boundaries every 6,000 characters,
which splits functions in half. With them a Chunk is a whole function, class
or README section, which is the unit a question is usually about.

## Goals

- A `CodeOutline` that returns the top-level functions and classes of `.py`, `.go`,
  `.js`, `.jsx`, `.ts` and `.tsx` files and the heading sections of `.md`
  files, as `LineRange`s numbered the way the domain numbers lines.
- Every list it returns passes the domain's own check: file order, no
  overlap, no line past the end of the file.
- Tests run the real parsers, offline, in the default `uv run pytest` and in
  CI.

## Non-goals

- Symbols for the knowledge graph (ADR 0006 says the same parse feeds them;
  that is a later phase).
- Sections inside a class. A class is one section; one too long for a Chunk
  is cut again at lines by the domain.
- Grammars for YAML and Dockerfile. They have no functions to cut at, so the
  outline returns `[]` for them, as for any file type it does not know.
- Tuning which constructs count as sections. That is done on the Golden set
  in phase 2.

## Anti-goals (failure even if the tests pass)

- `index` stopping on a real repo because an outline broke the domain's
  check (`InvalidOutline`): two definitions on one line, a file with a
  stray carriage return, a file that does not parse.
- Line numbers one off, so a Chunk's permalink highlights the wrong lines.
- A test or an `index` run that needs the network to load a grammar.

## Design (Claude's calls, for the builder to check)

### Three small adapters, not one

The plan names one class, `TreeSitterCodeOutline`, that also handles
Markdown. That name would not be true, and the module would wrap two
libraries and change for two reasons. Instead:

```text
adapters/
├── tree_sitter_code_outline.py    TreeSitterCodeOutline    tree-sitter only
├── markdown_heading_outline.py    MarkdownHeadingOutline   markdown-it only
└── code_outline_by_file_type.py   CodeOutlineByFileType    picks one of the two
```

All three implement `CodeOutline`.
`CodeOutlineByFileType(code: CodeOutline, markdown: CodeOutline)` sends
`.md` paths to `markdown` and every other path to `code`. It is the one the
CLI wires in (Task 13). File extensions are matched without regard to case.

### Official grammar wheels, not `tree-sitter-language-pack`

The plan and `docs/architecture.md` name `tree-sitter-language-pack`.
Checked on Python 3.14: its current release (2.1.0) no longer ships
grammars in the wheel. It downloads each one from the network the first
time it is used and caches it under `~/.cache`. That breaks the offline
goal and adds a download step to CI and to the server.

The tree-sitter project publishes one wheel per grammar with the compiled
parser inside. Verified together on Python 3.14:

| Package | Version |
| --- | --- |
| `tree-sitter` | 0.27.0 |
| `tree-sitter-python` | 0.25.0 |
| `tree-sitter-go` | 0.25.0 |
| `tree-sitter-javascript` | 0.25.0 |
| `tree-sitter-typescript` (has both `typescript` and `tsx`) | 0.23.2 |
| `markdown-it-py` | 4.3.0 |

This task updates the Chunking row of the stack table in
`docs/architecture.md`. In the "domain imports no SDK" contract in
`pyproject.toml` it adds the four grammar packages and removes
`tree_sitter_language_pack`. ADR 0006 names
tree-sitter, not the pack, so it stands as written.

### `TreeSitterCodeOutline`

Parses the file and reads only the direct children of the root node. A
child is a section when it is one of these:

| Files | Sections |
| --- | --- |
| `.py` | `def`, `async def`, `class`, each with its decorators |
| `.go` | `func`, method (`func (s *Server) …`), `type` |
| `.js`, `.jsx` | `function`, generator function, `class`, a `const`/`let`/`var` whose value is an arrow function or function expression |
| `.ts`, `.tsx` | the JavaScript list, plus `interface`, `enum`, `type` alias, `abstract class` and a function signature |

For JavaScript and TypeScript, an `export` or `export default` in front of
any of these is part of the section, including an unnamed
`export default function` or class. In TypeScript, `declare` in front of any
of these makes a section too (`declare const x: number` does not), and
overload signatures directly above a function join its section. A declaration with several variables
is a section if any of its values is a function. The plan lists only exported `const`
arrow functions; unexported ones are included because a React component is
commonly `const App = () => …` with `export default App` at the bottom.

Everything else at the top level (imports, constants, `if __name__ ==
"__main__":`, Go `const` and `var` blocks, `module.exports = …`) is left to
the domain's leftover Chunk.

Rules that keep the outline valid and useful:

- **Comments directly above a definition belong to it.** Go doc comments,
  JSDoc and `#` comments sit outside the definition's node. A run of
  comment-only lines that ends on the line just above a section, with no
  blank line between, is added to the section. Otherwise a function is
  retrieved without the comment that explains it. A comment followed by
  code on its own line (`/* note */ x = 1`) belongs to that code.
- **Sections that share a line are merged into one.**
  `function one() {} function two() {}` on one line gives two nodes with
  the same line; the domain rejects overlapping sections. The merge is the
  adapter's last step, after comments are added, so no earlier rule can
  produce an overlap.
- **A file that does not parse still gets an outline.** tree-sitter
  recovers from syntax errors and still reports the definitions it could
  read (verified: a broken `def` beside an intact one gives both). The
  adapter uses what it gets. Failing open is right here: Redaction has
  already run, and a poor outline only moves where a Chunk is cut.
- **Lines are numbered as the domain numbers them.** tree-sitter starts a
  new row only at a line feed, the same rule as `_numbered_lines` in
  `chunking.py`. A `\r\n` file, a form feed and U+2028 were checked and do
  not shift the numbers. A section's last line is the line of its last
  character.

Parsers are built once, in the constructor.

### `MarkdownHeadingOutline`

Parses with markdown-it's CommonMark preset and cuts at each top-level
`#` or `##` heading. A section runs from its heading line to the line
before the next such heading, or to the last line of the file. Lines before
the first heading are leftover lines. A `###` or deeper heading stays inside
its section.

- **Only `#`-style headings cut.** The underlined style (`Title` over
  `-----`) is ignored, because markdown-it reads YAML front matter
  (`title: x` over `---`) as an underlined heading.
- **YAML front matter is in no section.** It runs from a `---` first line
  to the next `---` line; a `#` comment inside it does not cut. A byte
  order mark at the start of the file is dropped before parsing (GitHub
  drops it too), so it cannot hide a heading on line 1.
- **Only headings at the top level cut.** A `#` inside a fenced code block
  is not a heading to markdown-it; a heading inside a quote or a list item
  is, and is skipped.
- **Carriage returns are replaced by spaces before parsing.** markdown-it
  treats a lone `\r` as a line break and the domain does not (verified:
  `a\rb\n# T` puts the heading on line 3 for markdown-it, line 2 for the
  domain). Replacing keeps both counts equal and changes no heading.
- **The last section ends at the file's last line as the domain counts
  it.** The domain's rule (split at line feeds; a final line feed starts no
  line) becomes a public function of `orgsight.ingestion` that both
  `chunking.py` and this adapter call, so the rule has one owner.

### Known and accepted

- A `#` title followed at once by a `##` heading gives a section of one
  line. So does a one-line `type Id = string`. These small Chunks are
  measured in phase 2 before any rule is added for them.
- Other extensions for the same languages (`.mjs`, `.cjs`, `.mts`,
  `.markdown`) get no outline until a repo needs them.

## Tests

In `tests/adapters/`, unmarked, offline. Samples are short strings written
inside each test, beside the ranges they expect. The plan's
`tests/fixtures/outline/` directory is dropped: a `.py` sample file would be
reformatted by ruff and its line numbers would move.

`TreeSitterCodeOutline`:

- Python: a decorated function and a class are sections; the decorator and
  a comment directly above are inside the range; a method is not its own
  section; `if __name__ == "__main__":` is not a section.
- Go: a `func`, a method and a `type` are sections, each with its doc
  comment; `const` and `var` are not.
- JavaScript (`.js` and `.jsx`): a function, a class, and a `const` arrow
  function, exported and not, are sections; `const n = 3` is not; JSX
  parses.
- TypeScript (`.ts` and `.tsx`): an interface, a `type` alias, an enum, an
  exported function, a decorated exported class and an abstract class are
  sections.
- Two functions on one line give one section.
- A comment separated from a function by a blank line is not in its
  section.
- A file with a syntax error still gives the section of its intact
  function.
- A `\r\n` file gives the same ranges as its `\n` twin.
- `export default function () {}` is a section; a TypeScript `namespace`
  is not.
- A `.yaml` file, a `Dockerfile` and an unknown extension give `[]`; an
  upper-case extension (`.PY`) is recognised.

`MarkdownHeadingOutline`:

- Sections start at `#` and `##`; a `###` stays inside; lines before the
  first heading are outside every section.
- A `#` line inside a fenced code block does not cut.
- YAML front matter does not cut.
- A heading inside a quote or a list item does not cut.
- A lone `\r` before a heading does not shift its line.
- A file with no heading gives `[]`.

`CodeOutlineByFileType`:

- A `.md` path goes to the Markdown outline, any other path to the code
  outline.

Against the domain:

- For one sample per file type, `chunk_document` with the real outline
  returns Chunks and does not raise `InvalidOutline`.

To observe once the tests pass (not a committed test): run the real outline
through `chunk_document` over every `.py` and `.md` file of this repo and
confirm none raises `InvalidOutline`.

Then all five checks (`make checks`) and the `clean-code-reviewer` agent on
the `src/` diff.

## Left to the builder

- Exact test names and sample texts.
- The name of the shared line-counting function in `orgsight.ingestion`.
- Whether tree-sitter sections are found by walking node types or by one
  tree-sitter query per language.

After approval, the plan's Task 6 is updated to match this spec (three
adapters, the grammar wheels, no fixtures directory), and Task 13 wires
`CodeOutlineByFileType`.
