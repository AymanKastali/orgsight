import dataclasses

import pytest

from orgsight.ingestion.source_document import (
    InvalidRepo,
    InvalidSourceDocumentRef,
    Repo,
    ReviewThread,
    SourceDocumentRef,
)
from tests.ingestion.builders import REPO, a_code_metadata, an_issue_metadata


def test_repo_parses_and_prints_owner_and_name():
    repo = Repo.parse("pallets/markupsafe")

    assert repo == Repo("pallets", "markupsafe")
    assert str(repo) == "pallets/markupsafe"


def test_repo_rejects_text_without_owner_and_name():
    with pytest.raises(InvalidRepo):
        Repo.parse("markupsafe")


def test_ref_parses_and_prints_a_code_path():
    ref = SourceDocumentRef.parse("pallets/markupsafe:src/markupsafe/__init__.py")

    assert ref.repo == Repo("pallets", "markupsafe")
    assert ref.path == "src/markupsafe/__init__.py"
    assert str(ref) == "pallets/markupsafe:src/markupsafe/__init__.py"


def test_ref_parses_an_issue_or_pull_request_number():
    ref = SourceDocumentRef.parse("pallets/markupsafe#412")

    assert ref.number == 412
    assert str(ref) == "pallets/markupsafe#412"


def test_ref_rejects_text_without_path_or_number():
    with pytest.raises(InvalidSourceDocumentRef):
        SourceDocumentRef.parse("pallets/markupsafe")


def test_ref_rejects_both_path_and_number():
    with pytest.raises(InvalidSourceDocumentRef):
        SourceDocumentRef(REPO, path="README.md", number=3)


def test_heading_of_an_issue_names_repo_number_and_title():
    metadata = an_issue_metadata(number=7, title="Escape fails on None")

    assert metadata.heading == "pallets/markupsafe#7 Escape fails on None"


def test_heading_of_code_is_its_repo_and_path():
    metadata = a_code_metadata(path="src/markupsafe/_native.py")

    assert metadata.heading == "pallets/markupsafe:src/markupsafe/_native.py"


def test_metadata_rejects_an_empty_version():
    with pytest.raises(ValueError, match="version"):
        dataclasses.replace(an_issue_metadata(), version="")


def test_a_review_thread_needs_at_least_one_comment():
    with pytest.raises(ValueError, match="comment"):
        ReviewThread("src/app.py", "+ x = 1", ())


def test_a_chunk_opens_with_the_heading_and_a_blank_line():
    metadata = a_code_metadata(path="src/app.py")

    assert metadata.chunk_opening == "pallets/markupsafe:src/app.py\n\n"


def test_code_metadata_must_name_a_file():
    with pytest.raises(ValueError, match="file"):
        dataclasses.replace(a_code_metadata(), ref=SourceDocumentRef(REPO, number=1))


def test_only_code_metadata_names_a_file():
    with pytest.raises(ValueError, match="file"):
        dataclasses.replace(an_issue_metadata(), ref=SourceDocumentRef(REPO, path="src/app.py"))


def test_code_metadata_gives_the_path_of_its_file():
    assert a_code_metadata(path="src/app.py").code_path == "src/app.py"
