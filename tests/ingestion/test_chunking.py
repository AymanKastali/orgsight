from itertools import pairwise

import pytest

from orgsight.ingestion.chunk import LineRange
from orgsight.ingestion.chunking import MAX_CHUNK_CHARACTERS, InvalidOutline, chunk_document
from orgsight.ingestion.source_document import Comment, ReviewVerdict
from tests.ingestion.builders import (
    a_code_document,
    a_comment,
    a_pull_request_document,
    a_review_thread,
    an_issue_document,
    an_issue_metadata,
    numbered_lines,
)
from tests.ingestion.fakes import FixedOutline

NO_SECTIONS = FixedOutline()


def ten_lines_with_two_sections():
    document = a_code_document(numbered_lines(10))
    return document, chunk_document(document, FixedOutline(LineRange(3, 5), LineRange(7, 9)))


def test_code_gets_one_chunk_per_section_then_one_for_the_leftover_lines():
    _, chunks = ten_lines_with_two_sections()

    assert [chunk.line_range for chunk in chunks] == [
        LineRange(3, 5),
        LineRange(7, 9),
        LineRange(1, 10),
    ]


def test_chunks_are_positioned_in_document_order():
    _, chunks = ten_lines_with_two_sections()

    assert [chunk.position for chunk in chunks] == [0, 1, 2]


def test_a_section_chunk_holds_exactly_its_lines():
    document, chunks = ten_lines_with_two_sections()

    assert chunks[0].text == f"{document.metadata.heading}\n\nline 3\nline 4\nline 5"


def test_the_leftover_chunk_holds_only_lines_outside_every_section():
    document, chunks = ten_lines_with_two_sections()

    assert chunks[2].text == f"{document.metadata.heading}\n\nline 1\nline 2\nline 6\nline 10"


def test_a_code_chunk_permalink_points_at_its_lines():
    document, chunks = ten_lines_with_two_sections()

    assert chunks[0].permalink == f"{document.metadata.permalink}#L3-L5"


def test_a_file_without_sections_is_one_chunk():
    document = a_code_document(numbered_lines(4))

    [chunk] = chunk_document(document, NO_SECTIONS)

    assert chunk.line_range == LineRange(1, 4)


def test_blank_leftover_lines_give_no_chunk():
    document = a_code_document("def f():\n    pass\n\n  \n")

    chunks = chunk_document(document, FixedOutline(LineRange(1, 2)))

    assert [chunk.line_range for chunk in chunks] == [LineRange(1, 2)]


def test_a_blank_file_gives_no_chunks():
    assert chunk_document(a_code_document("\n\n"), NO_SECTIONS) == []


def test_an_empty_file_gives_no_chunks():
    assert chunk_document(a_code_document(""), NO_SECTIONS) == []


def test_a_section_longer_than_the_limit_splits_at_line_boundaries():
    document = a_code_document(numbered_lines(2_000))

    chunks = chunk_document(document, FixedOutline(LineRange(1, 2_000)))

    assert len(chunks) > 1
    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS for chunk in chunks)
    assert all(chunk.text.startswith(f"{document.metadata.heading}\n\n") for chunk in chunks)
    lines_of_all_chunks = [
        line for chunk in chunks for line in chunk.text.split("\n\n", 1)[1].split("\n")
    ]
    assert lines_of_all_chunks == numbered_lines(2_000).splitlines()


def test_the_pieces_of_a_split_section_cover_consecutive_lines():
    document = a_code_document(numbered_lines(2_000))

    chunks = chunk_document(document, FixedOutline(LineRange(1, 2_000)))

    ranges = [chunk.line_range for chunk in chunks if chunk.line_range is not None]
    assert len(ranges) == len(chunks)
    assert ranges[0].first == 1
    assert ranges[-1].last == 2_000
    assert all(later.first == earlier.last + 1 for earlier, later in pairwise(ranges))


def test_a_line_longer_than_the_limit_is_cut_by_characters():
    document = a_code_document("x" * 15_000)

    chunks = chunk_document(document, NO_SECTIONS)

    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS for chunk in chunks)
    assert sum(chunk.text.count("x") for chunk in chunks) == 15_000
    assert {chunk.line_range for chunk in chunks} == {LineRange(1, 1)}


def test_only_line_feeds_start_a_new_line():
    # str.splitlines would also split at the form feed and at the line separator U+2028.
    document = a_code_document("a\x0cb\u2028c\ndef f(): pass\n")

    chunks = chunk_document(document, FixedOutline(LineRange(2, 2)))

    assert chunks[0].text.endswith("\n\ndef f(): pass")


def test_overlapping_section_ranges_are_rejected():
    document = a_code_document(numbered_lines(10))

    with pytest.raises(InvalidOutline):
        chunk_document(document, FixedOutline(LineRange(1, 5), LineRange(4, 8)))


def test_a_section_range_past_the_last_line_is_rejected():
    document = a_code_document(numbered_lines(10))

    with pytest.raises(InvalidOutline):
        chunk_document(document, FixedOutline(LineRange(9, 11)))


def test_a_heading_that_leaves_no_room_for_text_is_rejected():
    room_for_a_title = MAX_CHUNK_CHARACTERS - len(an_issue_metadata(title="").chunk_opening)
    document = an_issue_document(title="t" * room_for_a_title)

    with pytest.raises(ValueError, match="heading"):
        chunk_document(document, NO_SECTIONS)


def test_a_heading_that_leaves_room_for_one_character_is_accepted():
    room_for_a_title = MAX_CHUNK_CHARACTERS - len(an_issue_metadata(title="").chunk_opening)
    document = an_issue_document("Body", title="t" * (room_for_a_title - 1))

    chunks = chunk_document(document, NO_SECTIONS)

    assert [len(chunk.text) for chunk in chunks] == [MAX_CHUNK_CHARACTERS] * 4


def test_every_piece_of_a_split_section_links_to_its_own_lines():
    document = a_code_document(numbered_lines(2_000))

    chunks = chunk_document(document, FixedOutline(LineRange(1, 2_000)))

    assert chunks[1].line_range is not None
    assert chunks[1].line_range.first > 1
    assert chunks[1].permalink == (
        f"{document.metadata.permalink}#L{chunks[1].line_range.first}-L{chunks[1].line_range.last}"
    )


def test_a_chunk_leaves_out_blank_lines_at_its_edges():
    document = a_code_document("import os\n\n\ndef f():\n    pass\n\n\nX = 1\n\n")

    _, leftover = chunk_document(document, FixedOutline(LineRange(4, 5)))

    assert leftover.line_range == LineRange(1, 8)
    assert leftover.text == f"{document.metadata.chunk_opening}import os\n\n\n\n\nX = 1"


def test_a_blank_piece_of_split_leftover_lines_gives_no_chunk():
    opening = a_code_document().metadata.chunk_opening
    one_full_chunk = "a" * (MAX_CHUNK_CHARACTERS - len(opening))
    document = a_code_document(f"{one_full_chunk}\n\n\n\ndef f():\n    pass\n")

    chunks = chunk_document(document, FixedOutline(LineRange(5, 6)))

    assert [chunk.line_range for chunk in chunks] == [LineRange(5, 6), LineRange(1, 1)]


def test_a_section_of_blank_lines_gives_no_chunk():
    document = a_code_document("\n\n\nx = 1\n")

    chunks = chunk_document(document, FixedOutline(LineRange(1, 2)))

    assert [chunk.line_range for chunk in chunks] == [LineRange(4, 4)]


def test_section_ranges_sharing_a_line_are_rejected():
    document = a_code_document(numbered_lines(10))

    with pytest.raises(InvalidOutline):
        chunk_document(document, FixedOutline(LineRange(1, 5), LineRange(5, 8)))


def test_section_ranges_out_of_file_order_are_rejected():
    document = a_code_document(numbered_lines(10))

    with pytest.raises(InvalidOutline):
        chunk_document(document, FixedOutline(LineRange(7, 9), LineRange(3, 5)))


def test_an_issue_is_its_body_then_its_comments_in_one_group():
    document = an_issue_document("It crashes.", (a_comment("Same here."), a_comment("Fixed.")))

    body, comments = chunk_document(document, NO_SECTIONS)

    heading = document.metadata.heading
    assert body.text == f"{heading}\n\nIt crashes."
    assert comments.text == (
        f"{heading}\n\noctocat commented:\nSame here.\n\noctocat commented:\nFixed."
    )


def test_issue_chunks_have_no_line_range():
    document = an_issue_document("It crashes.", (a_comment("Same here."),))

    chunks = chunk_document(document, NO_SECTIONS)

    assert [chunk.line_range for chunk in chunks] == [None, None]


def test_the_body_chunk_links_to_the_document():
    document = an_issue_document("It crashes.")

    [body] = chunk_document(document, NO_SECTIONS)

    assert body.permalink == document.metadata.permalink


def test_an_issue_with_an_empty_body_and_no_comments_is_one_chunk_of_its_heading():
    document = an_issue_document("")

    [chunk] = chunk_document(document, NO_SECTIONS)

    assert chunk.text == f"{document.metadata.heading}\n\n"


def test_a_pull_request_is_body_then_review_threads_then_comments():
    document = a_pull_request_document(
        "Adds retries.",
        comments=(a_comment("Looks good."),),
        review_threads=(a_review_thread("+ retries = 3", "Why three?"),),
    )

    body, thread, comments = chunk_document(document, NO_SECTIONS)

    heading = document.metadata.heading
    assert body.text == f"{heading}\n\nAdds retries."
    assert thread.text == (
        f"{heading}\n\nReview of src/app.py:\n+ retries = 3\n\noctocat commented:\nWhy three?"
    )
    assert comments.text == f"{heading}\n\noctocat commented:\nLooks good."


@pytest.mark.parametrize(
    ("verdict", "opening"),
    [
        (ReviewVerdict.CHANGES_REQUESTED, "alice requested changes:\n"),
        (ReviewVerdict.APPROVED, "alice approved:\n"),
        (ReviewVerdict.COMMENTED, "alice reviewed:\n"),
        (None, "alice commented:\n"),
    ],
)
def test_a_comment_opens_with_its_author_and_verdict(verdict, opening):
    permalink = "https://github.com/pallets/markupsafe/pull/1#pullrequestreview-5"
    comment = Comment("alice", "This leaks the token.", permalink, verdict=verdict)

    _, comments = chunk_document(a_pull_request_document(comments=(comment,)), NO_SECTIONS)

    assert f"{opening}This leaks the token." in comments.text


def test_each_review_thread_is_its_own_chunk():
    document = a_pull_request_document(
        review_threads=(a_review_thread("+ a = 1", "One"), a_review_thread("+ b = 2", "Two"))
    )

    chunks = chunk_document(document, NO_SECTIONS)

    assert len(chunks) == 3


def test_a_comment_group_links_to_its_first_comment():
    document = an_issue_document(
        comments=(a_comment("First", comment_id=7), a_comment("Second", comment_id=8))
    )

    _, comments = chunk_document(document, NO_SECTIONS)

    assert comments.permalink.endswith("#issuecomment-7")


def test_a_review_thread_links_to_its_first_comment():
    document = a_pull_request_document(review_threads=(a_review_thread("+ a = 1", "One", "Two"),))

    _, thread = chunk_document(document, NO_SECTIONS)

    first_comment, second_comment = document.review_threads[0].comments
    assert thread.permalink == first_comment.permalink != second_comment.permalink


def test_a_review_thread_longer_than_the_limit_splits_into_consecutive_chunks():
    replies = [f"reply {number} " + "word " * 20 for number in range(300)]
    document = a_pull_request_document(review_threads=(a_review_thread("+ a = 1", *replies),))

    _, *thread_chunks = chunk_document(document, NO_SECTIONS)

    assert len(thread_chunks) > 1
    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS for chunk in thread_chunks)
    assert sum(chunk.text.count("commented:") for chunk in thread_chunks) == 300
    assert "Review of src/app.py" in thread_chunks[0].text


def test_comments_that_exactly_fill_a_chunk_share_it():
    room = MAX_CHUNK_CHARACTERS - len(an_issue_document().metadata.chunk_opening)
    short_comment = a_comment("Same here.")
    rendered_short_comment = "octocat commented:\nSame here."
    room_for_the_filler = room - len(rendered_short_comment) - len("\n\n")
    filler_comment = a_comment("w" * (room_for_the_filler - len("octocat commented:\n")))
    document = an_issue_document(comments=(short_comment, filler_comment))

    _, comments = chunk_document(document, NO_SECTIONS)

    assert len(comments.text) == MAX_CHUNK_CHARACTERS


def test_comments_are_grouped_until_the_limit():
    comments = tuple(a_comment("word " * 500, comment_id=number) for number in range(5))
    document = an_issue_document(comments=comments)

    _, *groups = chunk_document(document, NO_SECTIONS)

    assert all(len(group.text) <= MAX_CHUNK_CHARACTERS for group in groups)
    assert [group.text.count("commented:") for group in groups] == [2, 2, 1]


def test_each_comment_group_links_to_its_first_comment():
    comments = tuple(a_comment("word " * 500, comment_id=number) for number in range(5))
    document = an_issue_document(comments=comments)

    _, *groups = chunk_document(document, NO_SECTIONS)

    assert [group.permalink for group in groups] == [
        comments[0].permalink,
        comments[2].permalink,
        comments[4].permalink,
    ]


def test_a_comment_longer_than_the_limit_splits_and_keeps_its_permalink():
    long_comment = a_comment(numbered_lines(2_000), comment_id=9)
    document = an_issue_document(comments=(long_comment,))

    _, *pieces = chunk_document(document, NO_SECTIONS)

    assert len(pieces) > 1
    assert all(len(piece.text) <= MAX_CHUNK_CHARACTERS for piece in pieces)
    assert {piece.permalink for piece in pieces} == {long_comment.permalink}
    assert sum(piece.text.count("line ") for piece in pieces) == 2_000


def test_a_body_longer_than_the_limit_splits_into_consecutive_chunks():
    document = an_issue_document(numbered_lines(2_000))

    chunks = chunk_document(document, NO_SECTIONS)

    heading = f"{document.metadata.heading}\n\n"
    assert len(chunks) > 1
    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS for chunk in chunks)
    assert all(chunk.text.startswith(heading) for chunk in chunks)
    body_lines = [line for chunk in chunks for line in chunk.text.removeprefix(heading).split("\n")]
    assert body_lines == numbered_lines(2_000).split("\n")
