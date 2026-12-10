"""Outlining code files by their top-level functions and classes, with tree-sitter.

tree-sitter parses a file into a syntax tree; the direct children of the tree's root are the
file's top-level pieces. tree-sitter's own words (node, point, row, field) stay inside this
module.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import override

import tree_sitter_go
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from orgsight.adapters.file_extension import file_extension
from orgsight.ingestion.chunk import LineRange
from orgsight.ingestion.chunking import CodeOutline

PYTHON_SECTION_TYPES = frozenset(
    {"function_definition", "class_definition", "decorated_definition"}
)
GO_SECTION_TYPES = frozenset({"function_declaration", "method_declaration", "type_declaration"})
JAVASCRIPT_SECTION_TYPES = frozenset(
    {"function_declaration", "generator_function_declaration", "class_declaration"}
)
TYPESCRIPT_SIGNATURE_TYPES = frozenset({"function_signature"})
TYPESCRIPT_SECTION_TYPES = (
    JAVASCRIPT_SECTION_TYPES
    | TYPESCRIPT_SIGNATURE_TYPES
    | {
        "interface_declaration",
        "enum_declaration",
        "type_alias_declaration",
        "abstract_class_declaration",
    }
)

JAVASCRIPT_VARIABLE_DECLARATION_TYPES = frozenset({"lexical_declaration", "variable_declaration"})
JAVASCRIPT_WRAPPER_TYPES = frozenset({"export_statement"})
TYPESCRIPT_WRAPPER_TYPES = JAVASCRIPT_WRAPPER_TYPES | {"ambient_declaration"}
FUNCTION_VALUE_TYPES = frozenset({"arrow_function", "function_expression", "generator_function"})
DEFAULT_EXPORT_SECTION_TYPES = FUNCTION_VALUE_TYPES | {"class"}

COMMENT_TYPE = "comment"
VALUE_FIELD = "value"
DECLARATION_FIELD = "declaration"


@dataclass(frozen=True, slots=True)
class _Grammar:
    """How one language is parsed, and which of its top-level nodes are sections.

    JavaScript and TypeScript also make a section of a variable whose value is a function
    (`const App = () => …`), and look through the wrappers `export` and, in TypeScript,
    `declare` to the declaration inside. A TypeScript overload signature is a section that
    leads into the function below it.
    """

    parser: Parser
    section_types: frozenset[str]
    variable_declaration_types: frozenset[str] = frozenset()
    wrapper_types: frozenset[str] = frozenset()
    signature_types: frozenset[str] = frozenset()
    default_export_section_types: frozenset[str] = frozenset()
    """Unnamed functions and classes, which stand at the top level only behind
    `export default`."""

    def is_section(self, node: Node) -> bool:
        declaration = self._unwrapped(node)
        if declaration.type in self.section_types:
            return True
        if declaration.type in self.variable_declaration_types:
            return any(map(_holds_a_function, declaration.named_children))
        return declaration.type in self.default_export_section_types

    def is_signature(self, node: Node) -> bool:
        return self._unwrapped(node).type in self.signature_types

    def _unwrapped(self, node: Node) -> Node:
        """The declaration inside `export`, `export default` and `declare`, which can nest
        (`export declare function`). Decorators written before `export` are inside its node."""
        while node.type in self.wrapper_types:
            inner = _wrapped_node(node)
            if inner is None:
                return node
            node = inner
        return node


def _wrapped_node(wrapper: Node) -> Node | None:
    """`export` holds its declaration in a field, `export default` its value in another, and
    `declare` its declaration as its first named child."""
    return (
        wrapper.child_by_field_name(DECLARATION_FIELD)
        or wrapper.child_by_field_name(VALUE_FIELD)
        or next(iter(wrapper.named_children), None)
    )


def _holds_a_function(variable_declarator: Node) -> bool:
    value = variable_declarator.child_by_field_name(VALUE_FIELD)
    return value is not None and value.type in FUNCTION_VALUE_TYPES


@dataclass(frozen=True, slots=True)
class _TopLevelPiece:
    lines: LineRange
    is_section: bool
    leads_in: bool
    """Joins the section that starts on the line below: comment-only lines, so a function is
    retrieved with the comment that explains it, and overload signatures."""


class TreeSitterCodeOutline(CodeOutline):
    """Sections of `.py`, `.go`, `.js`, `.jsx`, `.ts` and `.tsx` files; none for other files.

    A section is a top-level function, class or type, with the comment lines directly above
    it. Sections that would share a line are merged into one.
    """

    def __init__(self) -> None:
        javascript = _Grammar(
            _parser(tree_sitter_javascript.language()),
            JAVASCRIPT_SECTION_TYPES,
            JAVASCRIPT_VARIABLE_DECLARATION_TYPES,
            JAVASCRIPT_WRAPPER_TYPES,
            default_export_section_types=DEFAULT_EXPORT_SECTION_TYPES,
        )
        self._grammar_by_extension = {
            ".py": _Grammar(_parser(tree_sitter_python.language()), PYTHON_SECTION_TYPES),
            ".go": _Grammar(_parser(tree_sitter_go.language()), GO_SECTION_TYPES),
            ".js": javascript,
            ".jsx": javascript,
            ".ts": _typescript_grammar(tree_sitter_typescript.language_typescript()),
            ".tsx": _typescript_grammar(tree_sitter_typescript.language_tsx()),
        }

    @override
    def section_ranges(self, path: str, text: str) -> list[LineRange]:
        grammar = self._grammar_by_extension.get(file_extension(path))
        if grammar is None:
            return []
        pieces = _top_level_pieces(_parsed_root(grammar.parser, text), grammar)
        return _merged(_sections_with_their_lead_ins(pieces))


def _typescript_grammar(language_pointer: object) -> _Grammar:
    return _Grammar(
        _parser(language_pointer),
        TYPESCRIPT_SECTION_TYPES,
        JAVASCRIPT_VARIABLE_DECLARATION_TYPES,
        TYPESCRIPT_WRAPPER_TYPES,
        TYPESCRIPT_SIGNATURE_TYPES,
        DEFAULT_EXPORT_SECTION_TYPES,
    )


def _parser(language_pointer: object) -> Parser:
    return Parser(Language(language_pointer))


def _parsed_root(parser: Parser, text: str) -> Node:
    # tree-sitter counts rows at line feeds only, so a lone surrogate passed through as bytes
    # cannot shift a line number, and a file holding one is still outlined.
    return parser.parse(text.encode(errors="surrogatepass")).root_node


def _top_level_pieces(root: Node, grammar: _Grammar) -> list[_TopLevelPiece]:
    """A comment followed by code on its line (`/* note */ x = 1`) is part of that line's code,
    so it is left out."""
    return [
        _piece(child, grammar)
        for child in root.children
        if not _comes_before_code_on_its_line(child)
    ]


def _piece(node: Node, grammar: _Grammar) -> _TopLevelPiece:
    is_comment = node.type == COMMENT_TYPE
    starts_its_line = not _comes_after_code_on_its_line(node)
    return _TopLevelPiece(
        _lines(node),
        is_section=grammar.is_section(node),
        leads_in=(is_comment and starts_its_line) or grammar.is_signature(node),
    )


def _comes_before_code_on_its_line(node: Node) -> bool:
    following = node.next_sibling
    return (
        node.type == COMMENT_TYPE
        and following is not None
        and _lines(following).first == _lines(node).last
    )


def _comes_after_code_on_its_line(node: Node) -> bool:
    """`x = 1  # note`: siblings never overlap, so only the one before can share the line."""
    preceding = node.prev_sibling
    return preceding is not None and _lines(preceding).last == _lines(node).first


def _lines(node: Node) -> LineRange:
    """tree-sitter numbers rows from 0. A node that ends with a line feed ends at column 0 of
    the next row: its last line is the one that line feed closes."""
    start, end = node.start_point, node.end_point
    first_line = start.row + 1
    ends_with_a_line_feed = end.column == 0 and end.row > start.row
    last_line = end.row if ends_with_a_line_feed else end.row + 1
    return LineRange(first_line, last_line)


def _sections_with_their_lead_ins(pieces: Iterable[_TopLevelPiece]) -> Iterator[LineRange]:
    """A run of lead-in pieces, each on the line after the one before, joins the section that
    starts on the line after the run. One pass, so a file of many sections stays fast."""
    run_first_line: int | None = None
    previous_last_line = 0
    for piece in pieces:
        if piece.lines.first != previous_last_line + 1:
            run_first_line = None
        first_line = piece.lines.first if run_first_line is None else run_first_line
        if piece.is_section:
            yield LineRange(first_line, piece.lines.last)
        run_first_line = first_line if piece.leads_in else None
        previous_last_line = piece.lines.last


def _merged(ranges: Iterable[LineRange]) -> list[LineRange]:
    """Ranges that share a line become one (`function one() {} function two() {}`), and so do
    an overload signature and its function: the domain rejects sections that overlap."""
    merged: list[LineRange] = []
    for line_range in ranges:
        if merged and line_range.first <= merged[-1].last:
            merged[-1] = LineRange(merged[-1].first, max(merged[-1].last, line_range.last))
        else:
            merged.append(line_range)
    return merged
