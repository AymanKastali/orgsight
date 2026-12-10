# The first three steps, explained from zero

You are reading the guide to **Fetch → Redact → Chunk**, the first three steps
of OrgSight's indexing pipeline. Every code link below opens the real file at
the right line. Words in **bold** are defined in [CONTEXT.md](../../CONTEXT.md).

Read it in order. Each step has the same shape: **what and why**, **what goes
in and out**, **where the code is**, **what to try**.

---

## The big picture

```text
GitHub ──▶ 1. FETCH ──▶ 2. REDACT ──▶ 3. CHUNK ──▶ (4. embed ──▶ 5. store ──▶ 6. ask)
          documents     documents     small            not built yet
                        with secrets  pieces
                        blacked out
```

One idea runs through all three steps: **data goes in one end as a
`SourceDocument` and comes out the other end as smaller, safer `Chunk`s.**
Learn those two nouns first.

### The two nouns

**`SourceDocument`**: one thing from GitHub, whole. A source file, an issue, or a
pull request. It carries the text (`body`), its comments, and, for pull
requests, its review threads. See
[`SourceDocument`](../../src/orgsight/ingestion/source_document.py#L157).

**`Chunk`**: one small piece of a `SourceDocument`, the unit the system will
later search over. See [`Chunk`](../../src/orgsight/ingestion/chunk.py#L37).

Every `SourceDocument` has a "label" called
[`DocumentMetadata`](../../src/orgsight/ingestion/source_document.py#L93):
which repo, which file or issue number, the title, the link back to GitHub, and
its state (open, closed, merged, current). Its
[`heading`](../../src/orgsight/ingestion/source_document.py#L117) property is a
single line like `owner/repo:src/app.py` for code, or
`owner/repo#12 Login crashes` for an issue. We will meet it again in step 3.

> **Why "value objects"?** `SourceDocument`, `Chunk`, `Finding` and the rest are
> small, frozen, validated records. They are checked when created
> (`__post_init__`), so an invalid one can never exist anywhere in the program.
> Think of a database row with every constraint enforced in the constructor.

---

## Step 1: Fetch

### What and why

Download the raw material from GitHub: code files, issues, pull requests with
their comments and review threads.

### Honest status: only the shape exists

The real GitHub code is **not written yet** (plan Tasks 7 and 8). What exists is
the *contract* the future code must satisfy, plus the data record it produces:

- [`Connector`](../../src/orgsight/ingestion/connector.py#L10): "something that
  reads one kind of source from one repo and yields `SourceDocument`s". It is a
  `Protocol`, Python's way of declaring an interface.
- [`ReadableRepos`](../../src/orgsight/ingestion/connector.py#L26): "something
  that lists which repos the GitHub token can see".
- [`SourceDocument`](../../src/orgsight/ingestion/source_document.py#L157): what
  a connector will hand back.

### Why write the interface before the code?

This is the **ports and adapters** idea. The core of the program says what it
needs (`Connector`), and later a GitHub-specific adapter plugs in. Tests can use
a fake connector with no network at all. The tool
**import-linter** (`make checks`) fails the build if the core ever imports an
adapter. Its rules are in [`pyproject.toml`](../../pyproject.toml).

### Where the three kinds of source differ

[`Source`](../../src/orgsight/ingestion/source_document.py#L77) is `CODE`,
`ISSUE` or `PULL_REQUEST`. Code has a file path and no number; issues and PRs
have a number and no path. `DocumentMetadata` enforces this
([line 92](../../src/orgsight/ingestion/source_document.py#L104)).

### What to try

Open the tests that build a document by hand:
[`tests/ingestion/builders.py`](../../tests/ingestion/builders.py). Those helpers
(`a_code_document`, `an_issue_document`, `a_pull_request_document`) are how every
test creates a `SourceDocument` without touching GitHub.

---

## Step 2: Redact

### What and why

Everything that survives this step is **embedded, stored, and sent to an outside
AI (Claude)**. A pasted password or someone's email in an old issue must never
get that far. So before anything else, we find secrets and personal data and
replace each one with a placeholder:

```text
before:  "Crash on login, contact jane@example.com, token = <a real GitHub token>"
after:   "Crash on login, contact [REDACTED:email], token = [REDACTED:secret]"
```

**The rule you chose: strict. Never leak a secret.** When unsure, hide it.
Over-hiding is acceptable and visible (the indexer prints counts); a leak is not.

### The flow, in code

The whole step is one function:
[`redact_document`](../../src/orgsight/ingestion/redaction.py#L78). Read it
top to bottom. It:

1. builds a [`_TextRedactor`](../../src/orgsight/ingestion/redaction.py#L136)
   that holds two "finders" and a running count;
2. redacts the title, body, each comment, and each review thread (its diff and
   comments);
3. returns a [`RedactedDocument`](../../src/orgsight/ingestion/redaction.py#L73):
   the cleaned document plus counts (how many secrets, emails… were hidden).

Author logins are left alone: they are public GitHub metadata
([ADR 0005](../adr/0005-redaction-with-gitleaks-and-presidio.md)).

### The key idea: a `Finding`

A [`Finding`](../../src/orgsight/ingestion/redaction.py#L34) is just "something
sensitive of this *kind* lives at characters *start* to *end*". The domain code
never asks "how do you find secrets?". It asks two **ports**:

- [`SecretFinder`](../../src/orgsight/ingestion/redaction.py#L49): returns findings of kind `SECRET`
- [`PersonalDataFinder`](../../src/orgsight/ingestion/redaction.py#L53): returns emails, phones, cards, IBANs, IPs, person names

Then two plain functions do the rest:
[`merge_findings`](../../src/orgsight/ingestion/redaction.py#L117) joins
overlapping findings (a secret wins if both claim the same spot), and
[`replace_findings`](../../src/orgsight/ingestion/redaction.py#L103) swaps each
span for `[REDACTED:<kind>]`.

**Names are only redacted in prose** ([`PROSE_KINDS` vs
`CODE_KINDS`](../../src/orgsight/ingestion/redaction.py#L28)). In code, a name is
usually an identifier or a credit line, so hiding it would only damage the code.

### The two real finders (adapters)

These live outside the core, in `src/orgsight/adapters/`.

**[`GitleaksSecretFinder`](../../src/orgsight/adapters/gitleaks_secret_finder.py#L75)**
runs **gitleaks**, a separate program that knows hundreds of secret formats
(GitHub tokens, AWS keys…). Look at how paranoid it is, because each point closes
a way a secret could slip through:

- [`find_secrets`](../../src/orgsight/adapters/gitleaks_secret_finder.py#L82) and
  [`_run_gitleaks`](../../src/orgsight/adapters/gitleaks_secret_finder.py#L92):
  if gitleaks is missing, crashes, hangs, or prints something unexpected, it
  raises [`SecretScanFailed`](../../src/orgsight/adapters/gitleaks_secret_finder.py#L38)
  and indexing **stops**. It never passes text through unchecked ("fail closed").
- A `# gitleaks:allow` comment in a repo does **not** hide a token.
- A `.gitleaks.toml` in the repo or in the environment cannot loosen the rules.
- A base64-encoded secret redacts its **whole line**, because the decoded text
  never appears on the line itself
  ([`_ScannedText`](../../src/orgsight/adapters/gitleaks_secret_finder.py#L155)).

**[`PresidioPersonalDataFinder`](../../src/orgsight/adapters/presidio_personal_data_finder.py#L39)**
uses **Presidio** (pattern rules for emails, phones, cards…) plus **spaCy**, a
language model that recognises person names from context.

- [`find_personal_data`](../../src/orgsight/adapters/presidio_personal_data_finder.py#L54)
  maps Presidio's labels to our `FindingKind`s.
- [`SCORE_THRESHOLD = 0.3`](../../src/orgsight/adapters/presidio_personal_data_finder.py#L20):
  Presidio gives each match a confidence. We accept weak matches too (strict rule).
- Very long texts are cut into overlapping
  [windows](../../src/orgsight/adapters/presidio_personal_data_finder.py#L110) so
  an email split by a window edge is still found whole.

### What to try

- [`tests/ingestion/test_redaction.py`](../../tests/ingestion/test_redaction.py):
  the domain rules, with fake finders.
- [`tests/adapters/test_gitleaks_secret_finder.py`](../../tests/adapters/test_gitleaks_secret_finder.py):
  the real gitleaks, including the sneaky cases above. Notice
  `a_github_token()` at the top: the test *builds* a fake token at runtime, so
  no secret-looking text is ever committed.
- [`tests/adapters/test_presidio_personal_data_finder.py`](../../tests/adapters/test_presidio_personal_data_finder.py).

Run them: `uv run pytest tests/ingestion/test_redaction.py tests/adapters -v`

Background: [ADR 0005](../adr/0005-redaction-with-gitleaks-and-presidio.md),
[design spec](../superpowers/specs/2026-12-09-redaction-adapters-design.md).

---

## Step 3: Chunk

### What and why

Later, each piece of text becomes **one vector** (a list of numbers that
captures its meaning), and the system finds answers by comparing a question's
numbers to those vectors. One vector can only say "this text is about X" once:

- cut too big (a whole 2,000-line file) and many topics blur into mush;
- cut too small (one line) and it means nothing alone.

So we cut **where the author already cut**: one function, one class, one review
thread, one group of comments.

### The entry point

[`chunk_document`](../../src/orgsight/ingestion/chunking.py#L75) takes a
redacted `SourceDocument` and returns a list of
[`Chunk`](../../src/orgsight/ingestion/chunk.py#L37)s. Read it: it asks "is this
code or a conversation?" and calls one of two helpers.

### Every chunk starts with a heading

The [`heading`](../../src/orgsight/ingestion/source_document.py#L117) line from
the metadata is the first thing in every chunk. A chunk found by itself, with no
document around it, still says where it came from. Think of it as writing the
primary key into the row.

### Chunking code

[`_code_excerpts`](../../src/orgsight/ingestion/chunking.py#L101):

1. Number the lines **the way GitHub does**
   ([`_numbered_lines`](../../src/orgsight/ingestion/chunking.py#L114)): split
   only on `\n`. Python's `splitlines()` would also split on obscure characters
   and make our line numbers disagree with GitHub's, so links would point to the
   wrong lines.
2. Ask a **`CodeOutline`**
   ([port](../../src/orgsight/ingestion/chunking.py#L27)): "where do the
   functions and classes start and end?" The answer is a list of
   [`LineRange`](../../src/orgsight/ingestion/chunk.py#L17)s. **The real
   implementation (tree-sitter) is Task 6.** Until then tests use a hand-typed
   [`FixedOutline`](../../tests/ingestion/fakes.py).
3. Check the ranges make sense
   ([`_check_outline`](../../src/orgsight/ingestion/chunking.py#L123)): overlap
   or running past the file raises `InvalidOutline` instead of silently
   duplicating or losing text.
4. One chunk per section, in file order. Then **one "leftover" chunk**
   ([`_lines_outside`](../../src/orgsight/ingestion/chunking.py#L134)) holding
   everything outside all sections: imports, constants, the module docstring.
5. Each chunk's permalink is the file link plus `#L3-L5`, a direct link to its
   lines on GitHub
   ([`LineRange.anchor`](../../src/orgsight/ingestion/chunk.py#L28)).

### Chunking issues and pull requests

[`_conversation_excerpts`](../../src/orgsight/ingestion/chunking.py#L161), in
this order:

1. **Body**: always a chunk, even if empty, because the title in the heading is
   worth finding.
2. **Review threads**: one chunk each ("Review of `path`:", the diff, then the
   comments).
3. **Comments**: packed together in order until the next would not fit.

### When something is too big

The limit is
[`MAX_CHUNK_CHARACTERS = 6_000`](../../src/orgsight/ingestion/chunking.py#L21)
(the heading counts). Too big, then:

- cut at **line boundaries** into consecutive chunks
  ([`_cut_at_lines`](../../src/orgsight/ingestion/chunking.py#L188));
- a single line longer than the limit (a minified JavaScript bundle) is cut by
  **characters** ([`_character_cuts`](../../src/orgsight/ingestion/chunking.py#L209));
- both code and prose share **one** packing function,
  [`_packed`](../../src/orgsight/ingestion/chunking.py#L216), which fills a chunk
  greedily until the next piece would not fit.

This size is a first guess. Phase 2 tunes it against a set of real test
questions (the "Golden set").

### What to try

- [`tests/ingestion/test_chunking.py`](../../tests/ingestion/test_chunking.py)
  reads like a list of behaviours. Start with
  `test_code_gets_one_chunk_per_definition_then_one_for_the_leftover_lines`.
- See it on real code. In `uv run python`:

```python
from orgsight.ingestion.chunking import chunk_document
from orgsight.ingestion.chunk import LineRange
from tests.ingestion.builders import a_code_document, numbered_lines
from tests.ingestion.fakes import FixedOutline

document = a_code_document(numbered_lines(10))
for chunk in chunk_document(document, FixedOutline(LineRange(3, 5), LineRange(7, 9))):
    print(chunk.position, chunk.line_range, repr(chunk.text), chunk.permalink)
```

You get three chunks (lines 3–5, 7–9, then the leftover lines 1, 2, 6, 10), each
starting with the heading.

Background: [ADR 0006](../adr/0006-source-aware-chunking-with-tree-sitter.md),
[plan, Task 5](../superpowers/plans/2026-12-07-phase-1-foundation-and-baseline.md).

---

## How the three steps connect

```text
Connector.read(repo)            [step 1, port only for now]
      │  yields SourceDocument
      ▼
redact_document(document, SecretFinder, PersonalDataFinder)   [step 2]
      │  returns RedactedDocument (.document, .counts)
      ▼
chunk_document(document, CodeOutline)                          [step 3]
      │  returns list[Chunk]
      ▼
(embed, store, ask: later tasks)
```

Nothing yet *runs* these three in sequence. That arrives with the `index`
command later in phase 1. Until then each step is built and tested alone.

## Words you met

| Word | Meaning |
| --- | --- |
| **SourceDocument** | One whole thing from GitHub (file, issue, PR) |
| **Chunk** | A small piece of one, the unit searched later |
| **Finding** | A located secret or piece of personal data |
| **Port** | An interface the core declares (`Protocol`) |
| **Adapter** | Code that plugs a real tool into a port |
| **Outline** | Line ranges of a file's functions, classes or headings |
| **Value object** | A small frozen record, validated when created |
| **Fail closed** | When unsure or broken, stop instead of letting data through |

## Suggested reading order

1. [`source_document.py`](../../src/orgsight/ingestion/source_document.py): the data
2. [`redaction.py`](../../src/orgsight/ingestion/redaction.py): step 2, domain part
3. [`gitleaks_secret_finder.py`](../../src/orgsight/adapters/gitleaks_secret_finder.py): step 2, one adapter
4. [`chunk.py`](../../src/orgsight/ingestion/chunk.py) then [`chunking.py`](../../src/orgsight/ingestion/chunking.py): step 3
5. The matching test file for each, to see the behaviour as examples
