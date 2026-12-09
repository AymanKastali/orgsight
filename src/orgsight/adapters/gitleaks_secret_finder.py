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
# Settings that could replace the built-in rules with weaker ones.
GITLEAKS_CONFIG_VARIABLES = frozenset({"GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML"})


class SecretScanFailed(Exception):
    """gitleaks did not finish a scan, so the text cannot be trusted to hold no secret."""


@dataclass(frozen=True, slots=True)
class _Leak:
    """One secret gitleaks reported, on lines numbered from 1."""

    secret: str
    first_line: int
    last_line: int

    def __post_init__(self) -> None:
        if not (
            isinstance(self.secret, str)
            and self.secret
            and isinstance(self.first_line, int)
            and isinstance(self.last_line, int)
        ):
            raise ValueError(f"not a leak: {self.first_line}..{self.last_line}")


class GitleaksSecretFinder:
    def __init__(self, binary: str = "gitleaks") -> None:
        self._binary = binary

    def find_secrets(self, text: str) -> list[Finding]:
        scanned_text = _ScannedText(text)
        report = _run_gitleaks(self._binary, text)
        return [
            finding for leak in _parse_report(report) for finding in scanned_text.findings_for(leak)
        ]


def _run_gitleaks(binary: str, text: str) -> str:
    """Scans with the built-in rules only: no config variable, and an empty working directory."""
    environment = {
        name: value for name, value in os.environ.items() if name not in GITLEAKS_CONFIG_VARIABLES
    }
    with tempfile.TemporaryDirectory() as empty_directory:
        try:
            completed = subprocess.run(
                [binary, *GITLEAKS_STDIN_SCAN],
                input=text,
                capture_output=True,
                text=True,
                check=False,
                env=environment,
                cwd=empty_directory,
            )
        except OSError as error:
            raise SecretScanFailed(f"could not start {binary}: {error}") from error
    if completed.returncode != 0:
        raise SecretScanFailed(
            f"gitleaks exited with {completed.returncode}: {completed.stderr.strip()}"
        )
    return completed.stdout


def _parse_report(report: str) -> list[_Leak]:
    # The report itself is never quoted in the error: it holds the secrets.
    try:
        return [
            _Leak(entry["Secret"], entry["StartLine"], entry["EndLine"])
            for entry in json.loads(report)
        ]
    except (ValueError, TypeError, KeyError) as error:
        raise SecretScanFailed("gitleaks printed a report that is not the expected JSON") from error


class _ScannedText:
    """The scanned text, with its lines split the way gitleaks numbers them: on line feeds only."""

    def __init__(self, text: str) -> None:
        self._text = text
        # One more than each line's length, for its line feed; the last entry is past the end.
        self._line_starts = list(
            accumulate((len(line) + 1 for line in text.split("\n")), initial=0)
        )

    def findings_for(self, leak: _Leak) -> list[Finding]:
        """Every occurrence of the secret, plus its reported lines whole when it is not on them.

        gitleaks reports a base64-encoded secret by its decoded text, which is not on the line.
        """
        reported_lines = self._whole_lines(leak.first_line, leak.last_line)
        occurrences = self._occurrences(leak.secret)
        if any(_contains(reported_lines, occurrence) for occurrence in occurrences):
            return occurrences
        return [*occurrences, reported_lines]

    def _occurrences(self, secret: str) -> list[Finding]:
        findings = []
        start = self._text.find(secret)
        while start != -1:
            findings.append(Finding(FindingKind.SECRET, start, start + len(secret)))
            start = self._text.find(secret, start + 1)
        return findings

    def _whole_lines(self, first_line: int, last_line: int) -> Finding:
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


def _contains(outer: Finding, inner: Finding) -> bool:
    return outer.start <= inner.start and inner.end <= outer.end
