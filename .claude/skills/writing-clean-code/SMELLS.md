# Code smells

The catalogue used when reviewing or refactoring production code. Each smell
names what to look for and the refactoring that cures it. Sources: Fowler,
*Refactoring* (2nd edition); Martin, *Clean Code*, chapter 17.

A review is complete when every changed function, class and module has been
checked against every smell below.

## Naming and communication

| Smell | Sign | Cure |
| --- | --- | --- |
| Mysterious name | A reader must open the body to learn what it is | Rename; if no good name exists, the design is unclear |
| Obscured intent | Dense expressions, magic numbers, abbreviations | Explanatory variable, named constant, extract function |
| Inconsistency | The same thing done or named two ways | Pick one and apply it everywhere |
| Comments as deodorant | A comment explains what a block does | Extract function named after the comment; rename |
| Poorly placed information | A comment or constant describes code elsewhere | Move it beside what it describes |

## Size

| Smell | Sign | Cure |
| --- | --- | --- |
| Long function | Several steps or levels of abstraction in one body | Extract function, replace temp with query, decompose conditional |
| Long parameter list | Four or more parameters | Introduce parameter object, preserve whole object, remove flag argument |
| Large class | Many fields, many methods, several reasons to change | Extract class, extract superclass |
| Data clumps | The same few values travel together | Extract class, introduce parameter object |
| Primitive obsession | Strings and numbers standing for domain concepts | Replace primitive with object, replace type code with subclasses |
| Loops | A loop mixing filtering, mapping and accumulation | Replace loop with pipeline; split loop |
| Clutter | Unused variables, default constructors, dead imports | Delete |

## Duplication

| Smell | Sign | Cure |
| --- | --- | --- |
| Duplicated code | The same structure in two places | Extract function, pull up method, slide statements |
| Repeated switches | The same conditional on a type in several places | Replace conditional with polymorphism |
| Alternative classes with different interfaces | Two classes do the same job under different names | Change function declaration, move function, extract superclass |
| Duplicated knowledge | A rule, format or constant restated | Give it one owner and reference it |

## Responsibility

| Smell | Sign | Cure |
| --- | --- | --- |
| Divergent change | One module changes for several unrelated reasons | Split phase, extract class, move function |
| Shotgun surgery | One change edits many modules | Move function, move field, combine functions into class, inline |
| Feature envy | A method uses another class's data more than its own | Move function, extract function then move |
| Misplaced responsibility | Code sits where a reader would not look for it | Move it to where its name suggests |
| Inappropriate static | A function that should vary by type is static | Make it an instance method |
| Data class | Fields and accessors, with behaviour living elsewhere | Move function onto it, encapsulate record, remove setting method |
| Refused bequest | A subclass ignores or breaks what it inherits | Push down method and field; replace subclass or superclass with delegate |
| Base class depends on derivative | A parent names its children | Invert the dependency; move the knowledge down |
| Code at the wrong level of abstraction | Detail in a high-level module, or policy in a low-level one | Move it to the layer it belongs to |

## Coupling

| Smell | Sign | Cure |
| --- | --- | --- |
| Message chains | `a.b().c().d()` | Hide delegate, extract function and move it |
| Middle man | A class that mostly forwards calls | Remove middle man, inline function |
| Insider trading | Two modules exchange each other's internals | Move function, move field, hide delegate, replace inheritance with delegation |
| Global data | State reachable and changeable from anywhere | Encapsulate variable; narrow its scope |
| Mutable data | Updates far from where the value is read | Encapsulate variable, split variable, separate query from modifier, change reference to value |
| Artificial coupling | Things that do not depend on each other share a home | Move each to where it is used |
| Hidden temporal coupling | Calls must run in an order nothing enforces | Pass each step's result to the next |
| Logical dependency not physical | A module assumes something about another | Make the assumption an explicit call or parameter |
| Transitive navigation | A module reaches through its collaborator to a third | Ask the direct collaborator for what is needed |

## Conditionals and control flow

| Smell | Sign | Cure |
| --- | --- | --- |
| Flag or selector argument | A boolean, enum or code picks behaviour | Split into one function per behaviour |
| Nested conditionals | The main path is indented under special cases | Replace nested conditional with guard clauses |
| Negative conditionals | `if (!isNotReady)` | Phrase positively; encapsulate the condition |
| Unencapsulated boundary condition | `+ 1` and `- 1` scattered through code | Compute once under a name |
| Output argument | A parameter is changed to return a result | Return the value, or move the function to the object it changes |
| Temporary field | A field set only in some circumstances | Extract class, introduce special case |
| Null as a signal | `null` returned or passed for "nothing" or "failed" | Special-case object, optional type, or exception |

## Speculation and dead weight

| Smell | Sign | Cure |
| --- | --- | --- |
| Speculative generality | Hooks, parameters or abstractions with no present use | Collapse hierarchy, inline function, inline class, remove parameter |
| Lazy element | A class or function that does too little to justify itself | Inline function, inline class |
| Dead code | Unreachable or uncalled code | Delete |
| Commented-out code | Code kept in a comment | Delete |
| Too much information | A wide interface, many public members | Hide what callers do not need |

## Behaviour

| Smell | Sign | Cure |
| --- | --- | --- |
| Obvious behaviour unimplemented | A function surprises a reader of its name | Implement what the name promises |
| Incorrect boundary behaviour | An edge case is assumed rather than handled | Handle it explicitly |
| Overridden safety | A warning, check or failing test is switched off | Fix the cause and switch it back on |
| Arbitrary structure | A design choice with no reason | Give it a reason or the conventional form |
| Several languages in one file | Markup, queries and code mixed | Separate them |
