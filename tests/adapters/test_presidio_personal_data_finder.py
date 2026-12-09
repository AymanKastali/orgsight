from orgsight.ingestion.redaction import (
    CODE_KINDS,
    PROSE_KINDS,
    Finding,
    FindingKind,
    merge_findings,
)

EMAIL_ONLY = frozenset({FindingKind.EMAIL})
SARAH = "I asked Sarah Connor about the deploy; her email is sarah@example.com."


def kinds_and_spans(text: str, findings: list[Finding]) -> set[tuple[FindingKind, str]]:
    return {(f.kind, text[f.start : f.end]) for f in merge_findings(findings)}


def test_a_name_and_an_email_in_prose_are_sliced_out_exactly(personal_data_finder):
    findings = personal_data_finder.find_personal_data(SARAH, PROSE_KINDS)

    assert kinds_and_spans(SARAH, findings) >= {
        (FindingKind.PERSON, "Sarah Connor"),
        (FindingKind.EMAIL, "sarah@example.com"),
    }


def test_names_are_not_reported_when_only_code_kinds_are_asked_for(personal_data_finder):
    findings = personal_data_finder.find_personal_data(SARAH, CODE_KINDS)

    assert FindingKind.PERSON not in {f.kind for f in findings}


def test_offsets_count_characters_not_bytes(personal_data_finder):
    text = "café 🔑 write to sarah@example.com"

    findings = personal_data_finder.find_personal_data(text, EMAIL_ONLY)

    assert kinds_and_spans(text, findings) == {(FindingKind.EMAIL, "sarah@example.com")}


def test_an_email_near_the_end_of_a_text_longer_than_max_length_is_found(personal_data_finder):
    text = "word " * 1_500 + "sarah@example.com"

    [finding] = personal_data_finder.find_personal_data(text, EMAIL_ONLY)

    assert text[finding.start : finding.end] == "sarah@example.com"


def test_an_email_cut_by_a_window_edge_is_found_whole(personal_data_finder):
    text = "w" * 2_992 + " sarah@example.com " + "word " * 100  # the email spans offset 3,000

    findings = personal_data_finder.find_personal_data(text, EMAIL_ONLY)

    assert kinds_and_spans(text, findings) == {(FindingKind.EMAIL, "sarah@example.com")}


def test_empty_text_gives_no_findings(personal_data_finder):
    assert personal_data_finder.find_personal_data("", PROSE_KINDS) == []
