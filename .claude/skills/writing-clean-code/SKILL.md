---
name: writing-clean-code
description: Use when writing, changing, refactoring or reviewing Python code or tests in OrgSight.
---

# Writing clean code in OrgSight

The rules from *Clean Code* (Martin), *Refactoring* (Fowler) and
*Domain-Driven Design* (Evans), applied to this repo. The target: a newcomer
who knows Python but none of our libraries reads a function and understands
what it does and why, without opening anything else.

Every rule applies to every change. Tooling enforces the mechanical half
(see the last section); the rest is judgment, and the `clean-code-reviewer`
agent checks it.

## Names

- Use the terms in `CONTEXT.md`. Code says `Candidate`, `Evidence`, `Asker`,
  `Retrieval`; a term missing from `CONTEXT.md` gets added there first.
- Name by intent in the domain, never by library jargon: Qdrant `points`,
  Neo4j `records` and Anthropic `content blocks` become `candidates`,
  `entities` and `answer_text` at the boundary.
- Classes are nouns from the domain, functions are verbs that say the
  outcome (`rerank_candidates`, `redact_secrets`). `Manager`, `Helper`,
  `Utils`, `Processor`, `Handler`, `Data`, `Info`, `process`, `handle` and
  `do` say nothing; find the domain word.
- Whole words: `question`, not `q`; `limit`, not `k`. Booleans read as
  predicates: `is_private`, `can_read`.

## Functions

- One thing, at one level of abstraction. A function either orchestrates
  steps or does one step's detail, never both. Order the file top-down:
  caller above callee.
- At most three parameters. More, or the same group passed together
  repeatedly (a data clump), becomes a value object.
- A boolean parameter that switches behaviour means two functions: split it.
- Command or query: a function changes state or returns a value, not both.
  No hidden side effects, such as writing `self.last_x` inside a getter.

## Modules and classes

- One reason to change per module. Group by domain concept
  (`ingestion/`, `answering/`), not by technical layer (`utils/`, `models/`).
- Prefer deep modules: a small interface hiding real work. A class that
  only forwards calls (middle man) or exists for one future implementation
  (speculative generality) goes.

## Domain model (Evans)

- **Value objects** for things defined by their attributes: `SourceDocument`,
  `Chunk`, `Citation`, `Evidence`. `@dataclass(frozen=True, slots=True)`,
  validated in `__post_init__` so an invalid one cannot exist. Wrap
  primitives that carry rules (a permalink, a repo name, a commit SHA)
  instead of passing bare `str`.
- **Entities** have identity that survives change (`Answer`, `Feedback`,
  graph Entities); equality is by id.
- **Behaviour lives on the model.** Rules about a Chunk are methods on
  `Chunk`, not free functions in a service that pokes at its fields.
- **Anti-corruption layer.** GitHub API shapes exist only inside a
  Connector. SDK types (`anthropic`, `voyageai`, `cohere`, `qdrant_client`,
  `neo4j`, `githubkit`, `redis`, `sqlalchemy`) exist only inside the adapter
  that wraps that SDK; the adapter translates to and from domain objects.
- **Ports in the domain, adapters outside.** The domain declares what it
  needs as a `typing.Protocol` named in domain language
  (`ChunkIndex.search(question, asker)`); adapters implement it
  (`QdrantChunkIndex`). The domain imports no adapter and no SDK.
- **Domain events** are named in the past tense (`SourceDocumentChanged`,
  `AnswerRated`) and are immutable.

## Errors

- Raise exceptions named in the domain (`AskerCannotReadRepo`), never return
  error codes or `None` to signal failure.
- Catch only what you can handle, at the boundary that can handle it. Every
  `except` names its exception type and either recovers or re-raises with
  context (`raise ... from error`).

## Comments

- Comments say why: a constraint, a trade-off, a link to an issue. A comment
  that says what the code does means the code needs a better name.
- Commented-out code and unused code are deleted; git remembers them.

## Duplication and speculation

- Each piece of knowledge lives in one place. Two copies of a rule, a
  prompt fragment or a constant get one owner.
- Build what the current task needs. Unused parameters, config knobs,
  abstract base classes with one implementation and "for later" hooks are
  removed. A Protocol at a port is not speculative: it is the boundary.

## Tests

- One behaviour per test, named for it:
  `test_rerank_keeps_top_candidates_when_more_than_limit`.
- Arrange, act, assert, in that order, separated by a blank line.
- Test through public interfaces. Replace our own ports with in-memory
  fakes; never mock an SDK directly, mock the adapter's port instead.
- Fast, independent, repeatable: no network, no shared state, no sleeps.

## Smells to hunt (Fowler)

Mysterious name · long function · long parameter list · data clumps ·
primitive obsession · feature envy (a method more interested in another
object's data) · flag argument · repeated `match`/`if` chains on a type ·
shotgun surgery (one change edits many modules) · divergent change (one
module changes for many reasons) · message chains (`a.b().c().d`) · middle
man · speculative generality · dead code · global mutable state.

## Enforced by tooling

`pyproject.toml` must enable, and the scaffold step sets up:

- ruff rules `E`, `W`, `F`, `I`, `N` (naming), `B`, `UP`, `SIM`, `RET`,
  `ARG` (unused arguments), `ERA` (commented-out code), `FBT` (boolean
  parameters), `C90` with `max-complexity = 8`, `PL` with `max-args = 4`,
  `max-branches = 8`, `max-statements = 25`, and `T20` (stray `print`).
- An import-linter contract that forbids the domain packages from importing
  any adapter package or SDK listed above.

A rule that tooling can check moves into that config instead of staying
here as prose.
