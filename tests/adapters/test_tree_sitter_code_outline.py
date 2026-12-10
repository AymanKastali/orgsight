import time

import pytest

from orgsight.adapters.tree_sitter_code_outline import TreeSitterCodeOutline
from orgsight.ingestion.chunk import LineRange
from tests.adapters.outline_samples import (
    GO,
    GO_SECTIONS,
    JAVASCRIPT,
    JAVASCRIPT_SECTIONS,
    PYTHON,
    PYTHON_SECTIONS,
    TYPESCRIPT,
    TYPESCRIPT_SECTIONS,
)

OUTLINE = TreeSitterCodeOutline()


def test_python_sections_are_functions_and_classes_with_decorator_and_comment():
    # the method (line 10) and `if __name__` (line 17) are not sections
    assert OUTLINE.section_ranges("client.py", PYTHON) == PYTHON_SECTIONS


def test_go_sections_are_types_methods_and_functions_with_doc_comments():
    # `const` (line 3) and `var` (line 14) are not sections
    assert OUTLINE.section_ranges("main.go", GO) == GO_SECTIONS


@pytest.mark.parametrize("path", ["app.js", "app.jsx"])
def test_javascript_sections_are_functions_classes_and_function_variables(path):
    # `const limit = 3` (line 3) is not a section; the JSX on line 15 parses
    assert OUTLINE.section_ranges(path, JAVASCRIPT) == JAVASCRIPT_SECTIONS


def test_generators_and_function_expressions_are_sections():
    text = "function* ids() {}\nvar handler = function () {};\nlet a = 1, b = () => a;\n"

    assert OUTLINE.section_ranges("a.js", text) == [
        LineRange(1, 1),
        LineRange(2, 2),
        LineRange(3, 3),
    ]


@pytest.mark.parametrize("path", ["user.ts", "user.tsx"])
def test_typescript_adds_interfaces_type_aliases_enums_and_abstract_classes(path):
    assert OUTLINE.section_ranges(path, TYPESCRIPT) == TYPESCRIPT_SECTIONS


@pytest.mark.parametrize(
    "text",
    ["export default function () {}\n", "export default class {}\n", "export default () => 1;\n"],
)
def test_an_unnamed_default_export_is_a_section(text):
    assert OUTLINE.section_ranges("a.js", text) == [LineRange(1, 1)]


@pytest.mark.parametrize("opening", ["namespace", "export namespace"])
def test_a_typescript_namespace_is_not_a_section(opening):
    assert OUTLINE.section_ranges("a.ts", f"{opening} Shapes {{\n  const side = 1;\n}}\n") == []


def test_two_functions_on_one_line_are_one_section():
    assert OUTLINE.section_ranges("a.js", "function one() {} function two() {}\n") == [
        LineRange(1, 1)
    ]


def test_a_comment_above_a_blank_line_is_not_in_the_section():
    text = "# About nothing below.\n\ndef f():\n    pass\n"

    assert OUTLINE.section_ranges("m.py", text) == [LineRange(3, 4)]


def test_a_comment_ending_a_code_line_is_not_in_the_section_below():
    text = "x = 1  # a note\ndef f():\n    pass\n"

    assert OUTLINE.section_ranges("m.py", text) == [LineRange(2, 3)]


def test_a_comment_between_two_functions_belongs_to_the_one_below():
    text = "def f():\n    pass\n# about g\ndef g():\n    pass\n"

    assert OUTLINE.section_ranges("m.py", text) == [LineRange(1, 2), LineRange(3, 5)]


def test_a_block_comment_and_a_line_comment_above_a_function_are_both_in_its_section():
    text = "/*\n * Block.\n */\n// and a line\nfunction f() {}\n"

    assert OUTLINE.section_ranges("a.js", text) == [LineRange(1, 5)]


def test_a_file_with_a_syntax_error_still_gives_its_intact_function():
    text = "def broken(:\n    pass\n\ndef intact():\n    return 1\n"

    assert LineRange(4, 5) in OUTLINE.section_ranges("m.py", text)


def test_carriage_returns_do_not_shift_the_ranges():
    assert OUTLINE.section_ranges("client.py", PYTHON.replace("\n", "\r\n")) == PYTHON_SECTIONS


def test_the_last_section_of_a_file_without_a_final_line_feed_ends_on_its_last_line():
    assert OUTLINE.section_ranges("m.py", "def f():\n    pass") == [LineRange(1, 2)]


def test_an_empty_file_has_no_sections():
    assert OUTLINE.section_ranges("m.py", "") == []


@pytest.mark.parametrize("path", ["config.yaml", "Dockerfile", "script.rb", "README.md"])
def test_a_file_type_without_a_grammar_has_no_sections(path):
    assert OUTLINE.section_ranges(path, "def f(): pass\n") == []


def test_an_upper_case_extension_is_recognised():
    assert OUTLINE.section_ranges("CLIENT.PY", PYTHON) == PYTHON_SECTIONS


def test_a_section_whose_node_ends_after_the_last_line_feed_ends_on_the_last_line():
    # broken Go: the function's node ends at column 0 of the row after the file's last line
    text = "package p\nfunc f() {\n\tselect {\n\tdefault:\n\t}\n"

    assert OUTLINE.section_ranges("p.go", text) == [LineRange(2, 5)]


@pytest.mark.parametrize("export", ["", "export "])
def test_overload_signatures_join_the_function_below(export):
    text = f"{export}function f(a: string): void;\n{export}function f(a: any) {{}}\n"

    assert OUTLINE.section_ranges("a.ts", text) == [LineRange(1, 2)]


def test_a_declared_function_or_class_is_a_section_and_a_declared_constant_is_not():
    text = (
        "declare function h(): void;\n"
        "\n"
        "export declare class C {}\n"
        "\n"
        "declare const x: number;\n"
        "\n"
        'declare module "m" {}\n'
    )

    assert OUTLINE.section_ranges("a.d.ts", text) == [LineRange(1, 1), LineRange(3, 3)]


def test_a_comment_before_code_on_its_line_does_not_cut_off_the_comment_above():
    text = "// about z\n/* inline */ function z() {}\n"

    assert OUTLINE.section_ranges("a.js", text) == [LineRange(1, 2)]


def test_a_comment_before_code_on_its_line_does_not_join_the_section_below():
    text = "/* inline */ const y = 1;\nfunction z() {}\n"

    assert OUTLINE.section_ranges("a.js", text) == [LineRange(2, 2)]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("p.go", "package p\n\nfunc a() {}\n// about b\nfunc b() {}\n"),
        ("a.js", "\n\nfunction a() {}\n// about b\nfunction b() {}\n"),
    ],
)
def test_a_comment_between_two_definitions_belongs_to_the_one_below_in_go_and_javascript(
    path, text
):
    assert OUTLINE.section_ranges(path, text) == [LineRange(3, 3), LineRange(4, 5)]


def test_jsx_at_the_top_level_of_a_tsx_file_parses():
    text = (
        "const App = () => <div>{1}</div>;\n"
        "\n"
        "export default function Page() {\n"
        "  return <App />;\n"
        "}\n"
    )

    assert OUTLINE.section_ranges("page.tsx", text) == [LineRange(1, 1), LineRange(3, 5)]


def test_a_lone_surrogate_does_not_stop_the_outline():
    text = "def f():\n    return '\ud800'\n"

    assert OUTLINE.section_ranges("m.py", text) == [LineRange(1, 2)]


def test_many_sections_are_outlined_in_linear_time():
    text = "# about f\ndef f():\n    pass\n" * 20_000

    started = time.perf_counter()
    ranges = OUTLINE.section_ranges("m.py", text)
    elapsed = time.perf_counter() - started

    assert len(ranges) == 20_000
    assert elapsed < 1.0
