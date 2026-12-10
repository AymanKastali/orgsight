import pytest

from orgsight.ingestion.chunk import Chunk, LineRange, file_lines
from tests.ingestion.builders import a_code_metadata, an_issue_metadata


def test_a_line_range_must_start_at_line_one_or_later():
    with pytest.raises(ValueError, match="line range"):
        LineRange(0, 3)


def test_a_line_range_cannot_end_before_it_starts():
    with pytest.raises(ValueError, match="line range"):
        LineRange(4, 3)


def test_a_line_range_may_cover_a_single_line():
    assert LineRange(3, 3).first == LineRange(3, 3).last


def test_a_chunk_must_start_with_its_document_heading():
    metadata = a_code_metadata()

    with pytest.raises(ValueError, match="heading"):
        Chunk(metadata, 0, "x = 1", LineRange(1, 1), metadata.permalink)


def test_a_chunk_position_cannot_be_negative():
    metadata = a_code_metadata()

    with pytest.raises(ValueError, match="position"):
        Chunk(metadata, -1, f"{metadata.heading}\n\nx = 1", LineRange(1, 1), metadata.permalink)


def test_a_line_range_prints_as_the_anchor_github_uses_for_lines():
    assert LineRange(3, 5).anchor == "L3-L5"


def test_a_code_chunk_needs_a_line_range():
    metadata = a_code_metadata()

    with pytest.raises(ValueError, match="line range"):
        Chunk(metadata, 0, f"{metadata.chunk_opening}x = 1", None, metadata.permalink)


def test_only_a_code_chunk_has_a_line_range():
    metadata = an_issue_metadata()

    with pytest.raises(ValueError, match="line range"):
        Chunk(metadata, 0, f"{metadata.chunk_opening}Body", LineRange(1, 1), metadata.permalink)


def test_file_lines_splits_at_line_feeds():
    assert file_lines("a\nb\n") == ["a", "b"]


def test_the_line_feed_that_ends_the_file_starts_no_line():
    assert file_lines("a\n") == ["a"]
    assert file_lines("a\n\n") == ["a", ""]


def test_only_a_line_feed_starts_a_new_line():
    assert file_lines("a\x0cb\u2028c\r\n") == ["a\x0cb\u2028c\r"]


def test_an_empty_file_has_no_lines():
    assert file_lines("") == []
