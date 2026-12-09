import dataclasses

import pytest

from orgsight.ingestion.redaction import (
    Finding,
    FindingKind,
    redact_document,
    replace_findings,
)
from tests.ingestion.builders import (
    a_code_document,
    a_comment,
    a_review_thread,
    an_issue_document,
)
from tests.ingestion.fakes import SubstringPersonalDataFinder, SubstringSecretFinder

EMAIL = "bob@x.io"
PERSONAL_DATA = SubstringPersonalDataFinder({EMAIL: FindingKind.EMAIL, "Bob": FindingKind.PERSON})


def test_each_finding_becomes_a_labelled_placeholder():
    text = "mail bob@x.io now"

    redacted = replace_findings(text, [Finding(FindingKind.EMAIL, 5, 13)])

    assert redacted == "mail [REDACTED:email] now"


def test_overlapping_findings_merge_into_one_placeholder_of_the_first_kind():
    text = "key=AKIA123 end"
    findings = [Finding(FindingKind.PERSON, 6, 11), Finding(FindingKind.SECRET, 4, 11)]

    assert replace_findings(text, findings) == "key=[REDACTED:secret] end"


def test_a_finding_that_runs_past_the_current_span_extends_it():
    text = "AKIA123 Bob."
    findings = [Finding(FindingKind.SECRET, 0, 7), Finding(FindingKind.PERSON, 5, 11)]

    assert replace_findings(text, findings) == "[REDACTED:secret]."


def test_a_finding_inside_another_is_absorbed_by_it():
    text = "see https://bob@x.io/page today"
    findings = [Finding(FindingKind.SECRET, 4, 25), Finding(FindingKind.EMAIL, 12, 20)]

    assert replace_findings(text, findings) == "see [REDACTED:secret] today"


def test_a_secret_wins_over_personal_data_found_at_the_same_offset():
    text = "AKIA123"
    findings = [Finding(FindingKind.PHONE, 0, 7), Finding(FindingKind.SECRET, 0, 7)]

    assert replace_findings(text, findings) == "[REDACTED:secret]"


def test_finding_rejects_an_empty_span():
    with pytest.raises(ValueError, match="span"):
        Finding(FindingKind.EMAIL, 3, 3)


def test_person_names_are_not_looked_for_in_code():
    finder = SubstringPersonalDataFinder()
    document = a_code_document(body="author = 'Bob'\n")

    redact_document(document, SubstringSecretFinder(), finder)

    assert FindingKind.PERSON not in finder.kinds_asked_by_text[document.body]


def test_person_names_are_redacted_from_issue_prose():
    document = an_issue_document(body="Bob says hi", comments=(a_comment("thanks Bob"),))

    redacted = redact_document(document, SubstringSecretFinder(), PERSONAL_DATA).document

    assert redacted.body == "[REDACTED:person] says hi"
    assert redacted.comments[0].text == "thanks [REDACTED:person]"


def test_secrets_are_redacted_from_code():
    document = a_code_document(body="token = 'ghp_abc'\n")

    redacted = redact_document(document, SubstringSecretFinder("ghp_abc"), PERSONAL_DATA).document

    assert redacted.body == "token = '[REDACTED:secret]'\n"


def test_title_is_redacted():
    document = an_issue_document(title=f"Mail {EMAIL} bounced")

    redacted = redact_document(document, SubstringSecretFinder(), PERSONAL_DATA).document

    assert redacted.metadata.title == "Mail [REDACTED:email] bounced"


def test_review_thread_hunk_and_comments_are_redacted():
    thread = a_review_thread(f"+ admin = '{EMAIL}'", "Bob, why?")
    document = dataclasses.replace(an_issue_document(), review_threads=(thread,))

    [redacted] = redact_document(
        document, SubstringSecretFinder(), PERSONAL_DATA
    ).document.review_threads

    assert redacted.diff_hunk == "+ admin = '[REDACTED:email]'"
    assert redacted.comments[0].text == "[REDACTED:person], why?"


def test_author_logins_stay():
    document = an_issue_document(comments=(a_comment("hi", author_login="Bob"),))

    redacted = redact_document(document, SubstringSecretFinder(), PERSONAL_DATA).document

    assert redacted.comments[0].author_login == "Bob"


def test_counts_report_findings_per_kind_across_body_and_comments():
    document = an_issue_document(body=f"mail {EMAIL}", comments=(a_comment(f"cc {EMAIL}"),))

    result = redact_document(document, SubstringSecretFinder(), PERSONAL_DATA)

    assert result.counts[FindingKind.EMAIL] == 2
    assert result.counts[FindingKind.SECRET] == 0


def test_a_finding_contains_a_span_inside_it_but_not_one_reaching_past_it():
    outer = Finding(FindingKind.SECRET, 2, 10)

    assert outer.contains(Finding(FindingKind.SECRET, 2, 10))
    assert not outer.contains(Finding(FindingKind.SECRET, 5, 11))
