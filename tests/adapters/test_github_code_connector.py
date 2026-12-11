import logging

import httpx2
import pytest

from orgsight.adapters.github_code_connector import GitHubCodeConnector
from orgsight.ingestion.connector import SourceReadFailed
from orgsight.ingestion.source_document import Source, SourceDocument
from tests.adapters.fake_github import (
    Answer,
    FakeGitHub,
    assert_holds_no_token_or_url,
    bytes_answer,
    failing_with,
    json_answer,
    recorded,
    redirect_to,
    refusal,
)
from tests.adapters.github_archives import an_archive
from tests.ingestion.builders import REPO

COMMITS = "/repos/pallets/markupsafe/commits"
RECORDED_SHA = recorded("commits_page.json")[0]["sha"]
TARBALL = f"/repos/pallets/markupsafe/tarball/{RECORDED_SHA}"
DOWNLOAD = f"/pallets/markupsafe/legacy.tar.gz/{RECORDED_SHA}"
SIGNED_DOWNLOAD_URL = f"https://codeload.github.com{DOWNLOAD}?token=signed-credential"
PATHS = {"commits": COMMITS, "tarball": TARBALL, "download": DOWNLOAD}


def a_github_holding(archive: bytes, **overrides: Answer) -> FakeGitHub:
    answers = {
        COMMITS: json_answer(200, recorded("commits_page.json")),
        TARBALL: redirect_to(SIGNED_DOWNLOAD_URL),
        DOWNLOAD: bytes_answer(archive),
    }
    return FakeGitHub(answers | {PATHS[step]: answer for step, answer in overrides.items()})


def read(github: FakeGitHub) -> list[SourceDocument]:
    return list(GitHubCodeConnector(github.client).read(REPO))


def test_the_connector_reads_code():
    assert GitHubCodeConnector(FakeGitHub({}).client).source is Source.CODE


def test_the_archive_of_the_newest_commit_is_read():
    github = a_github_holding(an_archive({"src/app.py": b"x = 1\n"}))

    [document] = read(github)

    assert document.metadata.version == RECORDED_SHA
    assert github.paths_asked() == [COMMITS, TARBALL, DOWNLOAD]


def test_the_download_is_not_sent_the_token():
    github = a_github_holding(an_archive({"src/app.py": b"x = 1\n"}))

    read(github)

    assert "authorization" not in github.requests[-1].headers


def test_only_the_newest_commit_is_asked_for():
    github = a_github_holding(an_archive({}))

    read(github)

    assert github.requests[0].url.params["per_page"] == "1"


def test_a_repo_with_no_commit_yields_nothing():
    github = a_github_holding(an_archive({}), commits=refusal(409))

    assert read(github) == []
    assert github.paths_asked() == [COMMITS]


@pytest.mark.usefixtures("waits")
@pytest.mark.parametrize("step", ["commits", "tarball", "download"])
@pytest.mark.parametrize(
    "answer",
    [refusal(404), refusal(500), failing_with(httpx2.ReadTimeout("timed out"))],
    ids=["404", "500", "timeout"],
)
def test_a_failed_request_fails_the_read_without_naming_the_token_or_a_url(step, answer):
    github = a_github_holding(an_archive({"a.py": b"x\n"}), **{step: answer})

    with pytest.raises(SourceReadFailed) as failure:
        read(github)

    assert "pallets/markupsafe" in str(failure.value)
    assert "signed-credential" not in str(failure.value)
    assert_holds_no_token_or_url(failure.value)


def test_an_archive_cut_short_fails_the_read():
    github = a_github_holding(an_archive({"a.py": b"x = 1\n" * 5000})[:200])

    with pytest.raises(SourceReadFailed):
        read(github)


def test_downloading_logs_no_url(caplog):
    caplog.set_level(logging.DEBUG)

    read(a_github_holding(an_archive({"a.py": b"x\n"})))

    assert [record.getMessage() for record in caplog.records if "http" in record.getMessage()] == []
