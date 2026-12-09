import base64
import stat

import pytest

from orgsight.adapters.gitleaks_secret_finder import GitleaksSecretFinder, SecretScanFailed
from orgsight.ingestion.redaction import FindingKind, merge_findings, replace_findings

# A gitleaks config that allows every match, as a repo or an environment could supply.
ALLOW_EVERYTHING = """
[extend]
useDefault = true
[allowlist]
regexes = ['.*']
"""


def a_github_token() -> str:
    """Built at runtime so no literal token is committed; mixed characters so gitleaks flags it."""
    return "ghp_" + "aB3dE6gH9k" * 3 + "mN2pQ5"


def a_line_holding_an_encoded_token(token: str) -> str:
    return "blob: " + base64.b64encode(f"token = '{token}'".encode()).decode()


def test_a_token_after_the_first_line_is_sliced_out_exactly():
    token = a_github_token()
    text = f"first line\ntoken = '{token}'\n"

    [finding] = GitleaksSecretFinder().find_secrets(text)

    assert finding.kind is FindingKind.SECRET
    assert text[finding.start : finding.end] == token


def test_every_occurrence_of_a_found_token_is_reported():
    token = a_github_token()
    text = f"a = '{token}'\nb = '{token}'\n"

    findings = GitleaksSecretFinder().find_secrets(text)

    assert [text[finding.start : finding.end] for finding in merge_findings(findings)] == [
        token,
        token,
    ]


def test_a_gitleaks_allow_comment_does_not_hide_a_token():
    text = f"token = '{a_github_token()}'  # gitleaks:allow\n"

    findings = GitleaksSecretFinder().find_secrets(text)

    assert findings != []


def test_a_base64_encoded_token_redacts_its_whole_line():
    encoded_line = a_line_holding_an_encoded_token(a_github_token())
    text = f"first\n{encoded_line}\nlast\n"

    [finding] = GitleaksSecretFinder().find_secrets(text)

    assert text[finding.start : finding.end] == encoded_line


def test_an_encoded_copy_is_redacted_even_when_the_plain_token_is_also_present():
    token = a_github_token()
    encoded_line = a_line_holding_an_encoded_token(token)
    text = f"plain = '{token}'\n{encoded_line}\n"

    findings = GitleaksSecretFinder().find_secrets(text)

    assert {token, encoded_line} <= {text[finding.start : finding.end] for finding in findings}


def test_only_line_feeds_separate_lines_for_the_whole_line_fallback():
    encoded_line = a_line_holding_an_encoded_token(a_github_token())
    text = f"a\u2028b\n{encoded_line}\n"  # str.splitlines would split at \u2028; gitleaks does not

    [finding] = GitleaksSecretFinder().find_secrets(text)

    assert text[finding.start : finding.end] == encoded_line


def test_a_gitleaks_config_in_the_environment_cannot_allow_a_token(monkeypatch, tmp_path):
    config = tmp_path / "allow-everything.toml"
    config.write_text(ALLOW_EVERYTHING)
    monkeypatch.setenv("GITLEAKS_CONFIG", str(config))

    findings = GitleaksSecretFinder().find_secrets(f"t = '{a_github_token()}'\n")

    assert findings != []


def test_offsets_count_characters_not_bytes():
    token = a_github_token()
    text = f"café 🔑\ntoken = '{token}'\n"

    [finding] = GitleaksSecretFinder().find_secrets(text)

    assert text[finding.start : finding.end] == token


def test_text_without_a_secret_gives_no_findings():
    assert GitleaksSecretFinder().find_secrets("just prose\nand more\n") == []


def test_empty_text_gives_no_findings():
    assert GitleaksSecretFinder().find_secrets("") == []


def test_a_missing_binary_fails_the_scan():
    with pytest.raises(SecretScanFailed):
        GitleaksSecretFinder(binary="/nonexistent/gitleaks").find_secrets("text")


def test_an_encoded_copy_on_the_same_line_as_the_plain_token_is_redacted():
    token = a_github_token()
    encoded_line = a_line_holding_an_encoded_token(token)
    text = f"plain = '{token}' {encoded_line}\n"

    redacted = replace_findings(text, GitleaksSecretFinder().find_secrets(text))

    assert encoded_line.removeprefix("blob: ") not in redacted


def test_a_gitleaks_config_given_inline_in_the_environment_cannot_allow_a_token(monkeypatch):
    monkeypatch.setenv("GITLEAKS_CONFIG_TOML", ALLOW_EVERYTHING)

    findings = GitleaksSecretFinder().find_secrets(f"t = '{a_github_token()}'\n")

    assert findings != []


def test_a_gitleaks_config_in_the_working_directory_cannot_allow_a_token(monkeypatch, tmp_path):
    (tmp_path / ".gitleaks.toml").write_text(ALLOW_EVERYTHING)
    monkeypatch.chdir(tmp_path)

    findings = GitleaksSecretFinder().find_secrets(f"t = '{a_github_token()}'\n")

    assert findings != []


def test_text_that_cannot_be_encoded_as_utf8_fails_the_scan():
    with pytest.raises(SecretScanFailed):
        GitleaksSecretFinder().find_secrets("lone surrogate \ud800")


def test_a_failing_gitleaks_fails_the_scan():
    with pytest.raises(SecretScanFailed):
        GitleaksSecretFinder(binary="false").find_secrets("text")


def test_a_report_that_is_not_the_expected_json_fails_the_scan(tmp_path):
    fake_gitleaks = tmp_path / "gitleaks"
    fake_gitleaks.write_text("#!/bin/sh\necho '{}'\n")
    fake_gitleaks.chmod(fake_gitleaks.stat().st_mode | stat.S_IEXEC)

    with pytest.raises(SecretScanFailed):
        GitleaksSecretFinder(binary=str(fake_gitleaks)).find_secrets("text")


def test_a_gitleaks_that_hangs_fails_the_scan(tmp_path):
    hanging_gitleaks = tmp_path / "gitleaks"
    hanging_gitleaks.write_text("#!/bin/sh\nexec sleep 10\n")
    hanging_gitleaks.chmod(hanging_gitleaks.stat().st_mode | stat.S_IEXEC)
    finder = GitleaksSecretFinder(binary=str(hanging_gitleaks), timeout_seconds=0.5)

    with pytest.raises(SecretScanFailed):
        finder.find_secrets("text")
