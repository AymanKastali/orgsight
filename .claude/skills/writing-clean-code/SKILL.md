---
name: writing-clean-code
description: Use when writing, changing, refactoring or reviewing production code. Not for tests.
---

# Writing clean code

The rules of *Clean Code* (Martin), *Refactoring* (Fowler), *Domain-Driven
Design* (Evans), the SOLID principles and *A Philosophy of Software Design*
(Ousterhout), in one place. The target reader is a newcomer who knows the
language but not this codebase or its libraries: they read one function and
understand what it does and why, without opening anything else.

Every rule applies to every change to production code. Tests are out of
scope: they are not written to these rules and not reviewed against them.

When reviewing or refactoring, also read [SMELLS.md](SMELLS.md): the full
catalogue of code smells, each with the refactoring that cures it.

## Names

- **Reveal intent.** A name answers why the thing exists, what it does and
  how it is used. A name that needs a comment is replaced.
- **Speak the domain.** Use the project's glossary (ubiquitous language)
  wherever the problem domain has a word; add a missing term to the glossary
  first. Use a well-known technical term (queue, visitor, factory) only where
  the domain has none.
- **One word per concept, one concept per word.** Pick `fetch`, `get` or
  `retrieve` once and keep it; give a second meaning its own word.
- **Tell the truth.** A name matches the real type and behaviour: an
  `accountList` is a list, and a function that also creates is named
  `getOrCreate`. Names include their side effects.
- **Make distinctions meaningful.** Names differ because the things differ;
  number series (`a1`, `a2`) and noise words (`Data`, `Info`, `Object`,
  `Manager`, `Helper`, `Processor`, `Utils`, `the`) get replaced by the word
  that says the difference.
- **Whole, pronounceable, searchable words.** Length grows with scope: a
  one-letter name lives only in a loop of a few lines.
- **Plain names.** The type system carries the type; names carry no type
  prefixes, member prefixes or interface markers.
- **Classes are nouns, functions are verbs.** Predicates read as questions
  (`isEmpty`, `canRead`). Accessors and mutators follow the language's
  convention.
- **Clear over clever.** Names say what they mean, without jokes, slang or
  culture-bound references.
- **Context comes from structure.** A class, module or namespace supplies the
  context; the name adds only what is missing (`Address.street`, rather than
  `addressStreet` or an application-wide prefix).
- **Name at the level of abstraction of the interface,** not of the current
  implementation (`Storage.save`, not `Storage.writeToDisk`).
- **Named constants replace magic numbers and strings.** The constant's name
  says what the value means.

## Functions

- **Small.** A function fits on a screen and rarely nests more than two
  levels; a block inside `if`, `else` or a loop is usually one call.
- **Do one thing.** If a section can be extracted under a name that is more
  than a restatement of its code, the function does more than one thing.
- **One level of abstraction per function.** A function either orchestrates
  steps or does one step's detail.
- **Stepdown rule.** The file reads top-down like a newspaper: each function
  is followed by the ones it calls, one level of abstraction lower.
- **Few arguments.** Zero is best, then one, then two; three needs a reason.
  A group passed together (a data clump) becomes an object.
- **Split on flags.** A boolean or selector argument that switches behaviour
  means two functions.
- **Arguments are inputs.** Results come back as return values; a function
  that must change something changes the object it belongs to.
- **Command-query separation.** A function either changes state or answers a
  question.
- **Side effects are visible.** A function does what its name promises and
  nothing else; it hides no initialisation, caching or state change.
- **Temporal coupling is explicit.** When calls must happen in an order, each
  step takes the previous step's result as its argument.
- **Bury conditionals on type.** A `switch` or `if` chain on a type appears
  once, inside a factory, and yields polymorphic objects; the rest of the
  code calls methods.
- **Guard clauses.** Handle special cases first and return; the main path
  stays unindented.
- **Encapsulate conditionals.** `if (shouldRetry(response))` over an inline
  boolean expression; phrase conditions positively.
- **Explanatory variables.** Break a long expression into named intermediate
  values.
- **Encapsulate boundary conditions.** `nextLevel = level + 1` is computed
  once, under a name.
- **Error handling is one thing.** A function that handles errors does only
  that: `try` is its first word, and the bodies of `try` and `catch` are
  calls.
- **Delete what is unused.** Uncalled functions, unused parameters and
  unreachable branches go; version control remembers them.

## Comments

- **Express it in code first.** A comment that says what the code does is
  replaced by a better name or an extracted function.
- **Comments that earn their place:** why a decision was made; a warning of a
  consequence; a clarification of an obscure external format or library
  behaviour; an emphasis on something that looks unimportant and is not; a
  `TODO` with enough context to act on; the contract of a public API; a
  required legal header.
- **Everything else is deleted:** redundant or mandated comments, journals
  and change history, attributions, position banners, closing-brace markers,
  commented-out code, comments about code elsewhere, and any comment that has
  gone stale. Version control holds history and authorship.
- **Comments are written with care:** accurate, brief, next to the code they
  describe, and corrected in the same change as that code.

## Formatting

- **The project's formatter and linter decide.** Their configuration is the
  team's rule; hand formatting follows it.
- **Newspaper order.** High-level concepts at the top of a file, details
  further down.
- **Vertical openness and density.** A blank line separates concepts; lines
  that belong together stay together.
- **Vertical distance.** Variables are declared where they are used;
  a caller sits above its callee and close to it; functions with conceptual
  affinity sit together.
- **Short lines, small files.** Indentation shows scope; a long file is a
  sign of several responsibilities.
- **Consistency.** Something done one way is done that way everywhere;
  follow the conventions already in the codebase and the language's standard
  ones.

## Objects and data structures

- **Hide the implementation.** An object exposes behaviour and keeps its data
  private; expose abstractions, not fields wrapped in getters and setters.
- **Objects or data structures, never hybrids.** An object has behaviour and
  hidden data; a data structure has public data and no behaviour. Use data
  structures (DTOs) at boundaries and objects inside.
- **Tell, don't ask.** Ask an object to do the work instead of pulling its
  data out and deciding for it.
- **Law of Demeter.** A method calls methods only on itself, its arguments,
  objects it creates and its own fields. A chain `a.b().c().d()` becomes one
  method on `a` that says what is wanted.
- **Behaviour lives with its data.** A method that uses another class's data
  more than its own moves to that class.
- **Immutable by default.** Mutable state is the exception and is kept small
  and local.

## Errors

- **Exceptions, not error codes.** A failure is raised; return values carry
  results only.
- **Never return or pass null.** Return an empty collection, a special-case
  object or an optional type; raise when the absence is a failure.
- **Name exceptions for the caller.** Exception types are defined by how the
  caller will handle them and are named in the domain's language.
- **Give context.** An exception says what was attempted and why it failed,
  and keeps its cause when re-raised.
- **Catch what you can handle, where you can handle it.** Every handler names
  the type it catches and either recovers or re-raises with context.
- **Fail fast.** Validate at the boundary and in constructors, so an invalid
  object cannot exist and a bad state is reported where it begins.
- **Wrap third-party failures.** Translate a library's exceptions into your
  own at the boundary.
- **Keep safeties on.** Compiler warnings, linter rules and failing checks
  are fixed, never silenced.

## Boundaries

- **Wrap what you do not own.** Third-party APIs and SDK types live behind an
  interface you define, in one adapter; the rest of the code sees your types.
- **Depend on the interface you wish you had.** Define the interface the
  application needs, then adapt the real thing to it.
- **Narrow the surface.** Pass your own small type across the codebase
  rather than a general-purpose container or a library object.

## Classes and modules

- **Small, measured in responsibilities.** A class or module can be described
  in about twenty-five words without "and", "or" or "but".
- **Single responsibility.** One reason to change, one actor it serves.
- **Open-closed.** New behaviour arrives as new code; existing code stays
  untouched.
- **Liskov substitution.** A subtype works anywhere its base type does,
  honouring the same contract.
- **Interface segregation.** Clients depend only on the methods they use;
  split wide interfaces by client.
- **Dependency inversion.** High-level policy and low-level detail both
  depend on abstractions; the abstraction belongs to the policy side.
- **High cohesion.** Each method uses most of the class's fields; a group of
  fields used by only some methods is a second class.
- **Low coupling.** A class knows as little as possible about others; base
  classes know nothing of their derivatives.
- **Composition over inheritance.** Inherit for a true is-a relation with a
  shared contract; otherwise compose.
- **Deep modules.** A small interface hiding real work. A class that only
  forwards calls, or exists for one imagined future, is removed.
- **Minimal interface.** Expose the least; every public name is a promise.
- **Group by what changes together.** Organise by domain concept, with
  dependencies pointing one way: no cycles, and the volatile depends on the
  stable.
- **Structure over convention.** Enforce a design decision with types and
  interfaces where the language allows.

## Systems

- **Separate construction from use.** Objects are built and wired in one
  place at startup (a composition root); business logic receives its
  dependencies through constructors or parameters.
- **Separate concerns.** Persistence, transport, logging and security stay
  out of business logic.
- **Configuration at the top.** Defaults and constants are decided at a high
  level and passed down.
- **Decide late, build simply.** Build the simplest architecture today's
  requirements need, in a form that can grow.
- **One step to build, one step to check.** A single command builds the
  system; a single command runs every check.

## Simple design

Kent Beck's four rules, in priority order. The design:

1. passes all its tests;
2. contains no duplication;
3. expresses the programmer's intent;
4. has the fewest classes and functions that satisfy 1 to 3.

Alongside them:

- **DRY.** Each piece of knowledge has one authoritative place: every rule,
  constant, algorithm and format.
- **YAGNI.** Build what the current requirement needs. Hooks, options and
  abstractions for imagined futures are removed. An interface at a real
  boundary is the boundary, and stays.
- **KISS.** Of two designs that work, take the one with fewer moving parts.
- **Least astonishment.** Code behaves as its name and signature lead a
  reader to expect, including at its edge cases.
- **Boy scout rule.** Leave the code you touch cleaner than you found it,
  within the scope of the change.
- **Understand the algorithm.** Code is finished when you can explain why it
  is correct, beyond having seen it pass.
- **Be precise.** Decisions are made on purpose: the right numeric type,
  explicit handling of concurrency and of every edge case.

## Concurrency

- **Keep concurrency code apart** from the code it coordinates.
- **Limit shared data.** Prefer copies and immutable values; guard what must
  be shared in as few places as possible.
- **Make threads independent.** Each works on its own data.
- **Keep critical sections small** and hold one lock at a time.
- **Know the library's concurrency tools** and use them before writing your
  own.
- **Design shutdown and failure early.** Every task has a way to stop, a
  timeout and an owner for its errors.

## Domain model

- **Ubiquitous language.** Code, conversation and documents use the same
  words; a change in language is a change in the model.
- **Make implicit concepts explicit.** A rule or constraint buried in an `if`
  gets a name and a type.
- **Value objects** are defined by their attributes: immutable, validated on
  creation, equal by value. Wrap primitives that carry rules or units.
- **Entities** have an identity that survives change; equality is by
  identity.
- **Aggregates.** A cluster of objects changes as one unit, through its root,
  which guards the invariants. Other aggregates are referenced by identity.
- **Factories** hide complex creation and return a valid whole.
- **Repositories** give collection-like access to aggregates and hide
  storage.
- **Domain services** hold a domain operation that belongs to no entity or
  value object; they are stateless.
- **Domain events** record something that happened: named in the past tense,
  immutable.
- **Intention-revealing interfaces and side-effect-free functions.** Complex
  logic sits in functions that return values; state changes sit in simple
  commands.
- **Bounded contexts.** A model applies within an explicit boundary; where
  two models meet, one translates.
- **Anti-corruption layer.** A translating layer keeps a foreign model's
  shapes and vocabulary out of your own.
- **Isolate the domain.** The domain layer depends on nothing outside itself.
  It declares the interfaces it needs (ports); infrastructure implements them
  (adapters).

## Mechanical rules

A rule a tool can check belongs in the project's linter, formatter, type
checker or architecture-test configuration. When you find one enforced only
by this prose, propose the configuration.
