"""Finding secrets with the gitleaks binary.

The builder's rule is strict: never leak a secret. A scan that cannot finish
raises `SecretScanFailed` instead of letting text through unscanned.
"""

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from itertools import accumulate
from typing import Any

from orgsight.ingestion.redaction import Finding, FindingKind

# --exit-code 0: a found leak exits 0, so any other exit code means the scan failed.
# --ignore-gitleaks-allow: a `gitleaks:allow` comment in the text must not hide a secret.
GITLEAKS_STDIN_SCAN = (
    "stdin",
    "--no-banner",
    "--log-level",
    "error",
    "--exit-code",
    "0",
    "--ignore-gitleaks-allow",
    "--report-format",
    "json",
    "--report-path",
    "-",
)
# Far longer than any one text takes; a hung gitleaks must stop indexing, not block it forever.
SCAN_TIMEOUT_SECONDS = 600
# Settings that could replace the built-in rules with weaker ones.
GITLEAKS_CONFIG_VARIABLES = frozenset({"GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML"})


class SecretScanFailed(Exception):
    """gitleaks did not finish a scan, so the text cannot be trusted to hold no secret."""


class InvalidReportedSecret(ValueError):
    """A gitleaks report entry with missing or mistyped fields."""


@dataclass(frozen=True, slots=True)
class _ReportedSecret:
    """One secret gitleaks reported, on lines numbered from 1.

    `was_encoded`: gitleaks found it by decoding (base64, hex…), so `secret` is the decoded
    text and the encoded copy on the reported lines does not contain it.
    """

    secret: str
    first_line: int
    last_line: int
    was_encoded: bool

    def __post_init__(self) -> None:
        if not self._has_expected_types():
            raise InvalidReportedSecret(
                f"not a reported secret: {self.first_line}..{self.last_line}"
            )

    def _has_expected_types(self) -> bool:
        return bool(
            isinstance(self.secret, str)
            and self.secret
            and isinstance(self.first_line, int)
            and isinstance(self.last_line, int)
            and isinstance(self.was_encoded, bool)
        )


class GitleaksSecretFinder:
    def __init__(
        self, binary: str = "gitleaks", timeout_seconds: float = SCAN_TIMEOUT_SECONDS
    ) -> None:
        self._binary = binary
        self._timeout_seconds = timeout_seconds

    def find_secrets(self, text: str) -> list[Finding]:
        scanned_text = _ScannedText(text)
        report = _run_gitleaks(self._binary, text, self._timeout_seconds)
        return [
            finding
            for reported_secret in _parse_report(report)
            for finding in scanned_text.findings_for(reported_secret)
        ]


def _run_gitleaks(binary: str, text: str, timeout_seconds: float) -> str:
    """Scans with the built-in rules only: no config variable, and an empty working directory."""
    with tempfile.TemporaryDirectory() as empty_directory:
        completed = _run_translating_failures(binary, text, timeout_seconds, empty_directory)
    if completed.returncode != 0:
        raise SecretScanFailed(
            f"gitleaks exited with {completed.returncode}: {completed.stderr.strip()}"
        )
    return completed.stdout


def _environment_without_gitleaks_config() -> dict[str, str]:
    return {
        name: value for name, value in os.environ.items() if name not in GITLEAKS_CONFIG_VARIABLES
    }


def _run_translating_failures(
    binary: str, text: str, timeout_seconds: float, working_directory: str
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [binary, *GITLEAKS_STDIN_SCAN],
            input=text,
            capture_output=True,
            encoding="utf-8",
            check=False,
            env=_environment_without_gitleaks_config(),
            cwd=working_directory,
            timeout=timeout_seconds,
        )
    except OSError as error:
        raise SecretScanFailed(f"could not start {binary}: {error}") from error
    except subprocess.TimeoutExpired:
        # `from None`: the expired call keeps whatever gitleaks had printed, secrets included.
        raise SecretScanFailed(f"gitleaks did not finish within {timeout_seconds}s") from None
    except UnicodeEncodeError as error:
        raise SecretScanFailed(f"the text is not valid UTF-8: {error.reason}") from None


def _parse_report(report: str) -> list[_ReportedSecret]:
    # Neither the message nor a chained exception may carry the report: it holds the secrets.
    not_the_expected_json = SecretScanFailed(
        "gitleaks printed a report that is not the expected JSON"
    )
    try:
        entries = json.loads(report)
        if not isinstance(entries, list):
            raise not_the_expected_json
        return [_reported_secret(entry) for entry in entries]
    except ValueError, TypeError, KeyError, AttributeError:
        raise not_the_expected_json from None


def _reported_secret(entry: dict[str, Any]) -> _ReportedSecret:
    return _ReportedSecret(
        secret=entry["Secret"],
        first_line=entry["StartLine"],
        last_line=entry["EndLine"],
        was_encoded=any(tag.startswith("decoded:") for tag in entry["Tags"]),
    )


class _ScannedText:
    """The scanned text, with its lines split the way gitleaks numbers them: on line feeds only."""

    def __init__(self, text: str) -> None:
        self._text = text
        # One more than each line's length, for its line feed; the last entry is past the end.
        self._line_starts = list(
            accumulate((len(line) + 1 for line in text.split("\n")), initial=0)
        )

    def findings_for(self, reported_secret: _ReportedSecret) -> list[Finding]:
        """Every occurrence of the secret, plus its reported lines whole when the secret was
        encoded there or, for any other reason, is not on them."""
        reported_lines = self._finding_of_lines(
            reported_secret.first_line, reported_secret.last_line
        )
        occurrences = self._occurrences(reported_secret.secret)
        is_on_reported_lines = any(
            reported_lines.contains(occurrence) for occurrence in occurrences
        )
        if is_on_reported_lines and not reported_secret.was_encoded:
            return occurrences
        return [*occurrences, reported_lines]

    def _occurrences(self, secret: str) -> list[Finding]:
        findings = []
        start = self._text.find(secret)
        while start != -1:
            findings.append(Finding(FindingKind.SECRET, start, start + len(secret)))
            start = self._text.find(secret, start + 1)
        return findings

    def _finding_of_lines(self, first_line: int, last_line: int) -> Finding:
        line_count = len(self._line_starts) - 1
        if not 1 <= first_line <= last_line <= line_count:
            raise SecretScanFailed(
                f"gitleaks reported lines {first_line}..{last_line} of {line_count}"
            )
        start = self._line_starts[first_line - 1]
        end_before_line_feed = self._line_starts[last_line] - 1
        if start == end_before_line_feed:
            raise SecretScanFailed(f"gitleaks reported a secret on empty line {first_line}")
        return Finding(FindingKind.SECRET, start, end_before_line_feed)
