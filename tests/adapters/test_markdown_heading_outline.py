import pytest

from orgsight.adapters.markdown_heading_outline import MarkdownHeadingOutline
from orgsight.ingestion.chunk import LineRange
from tests.adapters.outline_samples import MARKDOWN, MARKDOWN_SECTIONS

OUTLINE = MarkdownHeadingOutline()


def test_sections_start_at_first_and_second_level_headings():
    # line 1 is before the first heading; the `###` on line 9 stays inside its section
    assert OUTLINE.section_ranges("README.md", MARKDOWN) == MARKDOWN_SECTIONS


def test_a_hash_line_inside_a_code_fence_does_not_cut():
    text = "# Title\n\n```sh\n# not a heading\n```\n\n## Next\n"

    assert OUTLINE.section_ranges("README.md", text) == [LineRange(1, 6), LineRange(7, 7)]


def test_front_matter_does_not_cut():
    text = "---\ntitle: x\n---\n\n# Real\ntext\n"

    assert OUTLINE.section_ranges("post.md", text) == [LineRange(5, 6)]


def test_an_underlined_heading_does_not_cut():
    text = "Title\n=====\n\ntext\n## Two\n"

    assert OUTLINE.section_ranges("README.md", text) == [LineRange(5, 5)]


def test_a_heading_inside_a_quote_or_a_list_item_does_not_cut():
    text = "# Top\n\n> # Quoted\n\n- # Listed\n\ntext\n"

    assert OUTLINE.section_ranges("README.md", text) == [LineRange(1, 7)]


def test_a_lone_carriage_return_does_not_shift_a_heading():
    assert OUTLINE.section_ranges("README.md", "a\rb\n# T\nbody\n") == [LineRange(2, 3)]


def test_carriage_return_line_endings_give_the_same_ranges():
    assert OUTLINE.section_ranges("README.md", MARKDOWN.replace("\n", "\r\n")) == MARKDOWN_SECTIONS


def test_the_last_section_ends_at_the_last_line_the_domain_counts():
    assert OUTLINE.section_ranges("README.md", "# T\n\n\n") == [LineRange(1, 3)]
    assert OUTLINE.section_ranges("README.md", "# T") == [LineRange(1, 1)]


@pytest.mark.parametrize("text", ["just text\nmore\n", ""])
def test_a_file_without_a_heading_has_no_sections(text):
    assert OUTLINE.section_ranges("README.md", text) == []


def test_a_byte_order_mark_does_not_hide_the_first_heading():
    assert OUTLINE.section_ranges("README.md", "﻿# Title\ntext\n## B\n") == [
        LineRange(1, 2),
        LineRange(3, 3),
    ]


def test_a_comment_inside_front_matter_does_not_cut():
    text = "---\n# a yaml comment\ntitle: x\n---\nintro\n## Real\n"

    assert OUTLINE.section_ranges("post.md", text) == [LineRange(6, 6)]


def test_front_matter_after_a_byte_order_mark_does_not_cut():
    text = "﻿---\n# a yaml comment\n---\n## Real\n"

    assert OUTLINE.section_ranges("post.md", text) == [LineRange(4, 4)]


def test_a_last_heading_without_a_final_line_feed_is_its_own_section():
    assert OUTLINE.section_ranges("README.md", "# A\ntext\n## B") == [
        LineRange(1, 2),
        LineRange(3, 3),
    ]
