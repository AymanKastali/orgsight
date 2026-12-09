import logging

from orgsight.adapters.presidio_personal_data_finder import PresidioPersonalDataFinder
from orgsight.ingestion.redaction import (
    CODE_KINDS,
    PROSE_KINDS,
    Finding,
    FindingKind,
    merge_findings,
)
from tests.adapters.presidio_window import TEST_WINDOW_LENGTH

EMAIL_ONLY = frozenset({FindingKind.EMAIL})
PROSE_WITH_A_NAME_AND_AN_EMAIL = (
    "I asked Sarah Connor about the deploy; her email is sarah@example.com."
)


def kinds_and_spans(text: str, findings: list[Finding]) -> set[tuple[FindingKind, str]]:
    return {
        (finding.kind, text[finding.start : finding.end]) for finding in merge_findings(findings)
    }


def test_a_name_and_an_email_in_prose_are_sliced_out_exactly(personal_data_finder):
    findings = personal_data_finder.find_personal_data(PROSE_WITH_A_NAME_AND_AN_EMAIL, PROSE_KINDS)

    assert kinds_and_spans(PROSE_WITH_A_NAME_AND_AN_EMAIL, findings) >= {
        (FindingKind.PERSON, "Sarah Connor"),
        (FindingKind.EMAIL, "sarah@example.com"),
    }


def test_names_are_not_reported_when_only_code_kinds_are_asked_for(personal_data_finder):
    findings = personal_data_finder.find_personal_data(PROSE_WITH_A_NAME_AND_AN_EMAIL, CODE_KINDS)

    assert FindingKind.PERSON not in {finding.kind for finding in findings}


def test_offsets_count_characters_not_bytes(personal_data_finder):
    text = "café 🔑 write to sarah@example.com"

    findings = personal_data_finder.find_personal_data(text, EMAIL_ONLY)

    assert kinds_and_spans(text, findings) == {(FindingKind.EMAIL, "sarah@example.com")}


def test_an_email_near_the_end_of_a_text_longer_than_a_window_is_found(personal_data_finder):
    text = "word " * TEST_WINDOW_LENGTH + "sarah@example.com"

    [finding] = personal_data_finder.find_personal_data(text, EMAIL_ONLY)

    assert text[finding.start : finding.end] == "sarah@example.com"


def test_an_email_cut_by_a_window_edge_is_found_whole(personal_data_finder):
    text = "w" * (TEST_WINDOW_LENGTH - 8) + " sarah@example.com " + "word " * 100
    # The email starts 7 characters before the first window ends.

    findings = personal_data_finder.find_personal_data(text, EMAIL_ONLY)

    assert kinds_and_spans(text, findings) == {(FindingKind.EMAIL, "sarah@example.com")}


def test_empty_text_gives_no_findings(personal_data_finder):
    assert personal_data_finder.find_personal_data("", PROSE_KINDS) == []


def test_building_a_finder_logs_no_warnings(caplog):
    with caplog.at_level(logging.WARNING):
        PresidioPersonalDataFinder(window_length=TEST_WINDOW_LENGTH)

    assert caplog.records == []
