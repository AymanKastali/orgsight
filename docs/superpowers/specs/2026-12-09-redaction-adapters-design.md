# Redaction adapters: gitleaks and Presidio

Status: approved 2026-12-09

Phase 1, Task 4 of the
[plan](../plans/2026-12-07-phase-1-foundation-and-baseline.md). Terms are
defined in [CONTEXT.md](../../../CONTEXT.md).

## Intent

Task 3 built Redaction in the domain (`orgsight.ingestion.redaction`):
`redact_document` asks a `SecretFinder` and a `PersonalDataFinder` for
Findings and replaces each merged span with `[REDACTED:<kind>]`. So far
both finders are in-memory fakes. This task plugs in the real ones:
gitleaks for secrets, Presidio for personal data.

OrgSight indexes the builder's own repos
([ADR 0023](../../adr/0023-index-the-builders-own-repos.md)): 30 repos, 5 of
them private. Their issues and PRs can hold pasted config and other
people's names and emails. Everything that survives Redaction is embedded,
stored and later sent to Claude.

**The builder's rule: strict. Never leak a secret.** Hiding harmless text
(a variable that looks like a key, a service named like a person) is an
acceptable cost; `index` prints counts per kind, so over-redaction stays
visible and can be tuned later with evidence.

## Goals

- `GitleaksSecretFinder` implements `SecretFinder`; `PresidioPersonalDataFinder`
  implements `PersonalDataFinder`. Both return `Finding`s with character
  offsets into the text they were given.
- Every way a secret could slip through silently is closed: a failed scan
  stops indexing instead of passing text through unredacted.
- Tests run the real gitleaks binary and the real spaCy model, offline, in
  the default `uv run pytest` and in CI.

## Non-goals

- Tuning Presidio against real repo text. That happens when the builder's
  repos are first indexed (Task 16), from the printed counts.
- Custom gitleaks rules or Presidio recognizers.
- Redacting author logins; they stay (ADR 0005).
- Bot comment filtering (ADR 0005 places it at this step, but it belongs to
  the Connectors, Tasks 7 and 8).

## Anti-goals (failure even if the tests pass)

- A secret reaching Qdrant or Claude because gitleaks was missing, crashed,
  or printed something the adapter did not parse.
- A secret left in because the repo told gitleaks to skip it
  (`# gitleaks:allow`, `.gitleaksignore`, a repo-local `.gitleaks.toml`).
- Offsets one character off, leaving a fragment of a secret or email
  beside its placeholder.
- A test file containing a literal secret, which the pre-commit hook would
  (rightly) refuse to commit.

## Decided by the builder

- Strict over precise: when unsure, redact.
- The target is the builder's own repos, not the kptac org (ADR 0023).

## Design (Claude's calls, for the builder to check)

### `GitleaksSecretFinder`

Runs `gitleaks stdin` once per text with `subprocess.run`, text on stdin,
JSON report on stdout:

```text
gitleaks stdin --no-banner --log-level error --exit-code 0
  --ignore-gitleaks-allow --report-format json --report-path -
```

Verified against gitleaks 8.30.1:

- **`--exit-code 0`:** by default gitleaks exits 1 when it finds a leak,
  which is indistinguishable from a failure. With 0, any non-zero exit
  means the scan failed.
- **`--ignore-gitleaks-allow`:** without it, a `# gitleaks:allow` comment
  on a line hides a real GitHub token from the scan.
- **Built-in rules only:** the subprocess runs with `GITLEAKS_CONFIG` and
  `GITLEAKS_CONFIG_TOML` removed from its environment and its working
  directory set to a fresh empty temporary directory, so no config or
  `.gitleaksignore` from anywhere can weaken the rules.
- **Offsets from the `Secret` text, not the columns:** gitleaks's
  `StartColumn` is one too high on every line after the first (a token at
  character 8 of line 2 is reported at column 9). The adapter takes each
  finding's `Secret` field and returns a `Finding(SECRET, …)` for **every**
  occurrence of that string in the text. Repeats of a leaked secret
  elsewhere in the same text are then redacted too, which fits the strict
  rule. `Secret` rather than `Match`: `Match` includes the surrounding
  `key =` text, which is not secret.
- **When the `Secret` text is not on the reported lines, redact those
  lines whole.** gitleaks decodes base64 (and other encodings) by default
  and then reports the *decoded* token as `Secret`, tagged
  `decoded:base64`; that string never appears on the scanned line.
  Searching for it would find nothing, or only a plain copy elsewhere in
  the text, and leak the encoded secret. So for any finding with no
  occurrence of `Secret` inside lines `StartLine` to `EndLine`, for
  whatever reason, the adapter also returns one `Finding(SECRET, …)`
  covering those lines in full. gitleaks numbers lines from 1 and splits
  only on `\n`, so the adapter does too.
  Decoding stays on: it catches secrets a plain scan misses. A
  `StartLine` or `EndLine` outside the text raises `SecretScanFailed`.

**Failing closed.** A missing binary, a non-zero exit or a report that is
not the expected JSON raises `SecretScanFailed` (defined in the adapter,
message includes gitleaks's stderr). Nothing catches it; `index` stops.

The constructor takes the binary path, `GitleaksSecretFinder(binary="gitleaks")`,
so a test can point it at a path that does not exist.

### `PresidioPersonalDataFinder`

- One `AnalyzerEngine` per finder, built in `__init__` with a spaCy NLP
  engine on `en_core_web_lg` (via `NlpEngineProvider`), language `"en"`.
  Building it loads the model (seconds), so the composition root builds
  one finder and reuses it.
- `find_personal_data(text, kinds)` calls `analyze` with only the Presidio
  entities for the requested kinds and the score threshold, then maps back:

  | Presidio entity | FindingKind |
  | --- | --- |
  | `EMAIL_ADDRESS` | `EMAIL` |
  | `PHONE_NUMBER` | `PHONE` |
  | `CREDIT_CARD` | `CARD` |
  | `IBAN_CODE` | `IBAN` |
  | `IP_ADDRESS` | `IP_ADDRESS` |
  | `PERSON` | `PERSON` |

- **The score threshold is 0.3, not the plan's 0.5.** Presidio's
  pattern recognizers give weaker matches (phone numbers especially) scores
  below 0.5; the strict rule takes them. The value is a module constant,
  `SCORE_THRESHOLD`, checked against real text in Task 16.
- **Long texts.** spaCy refuses texts over the model's `max_length`
  (1,000,000 characters by default). The constructor takes a
  `window_length` (default 1,000,000, so tests can make it small) and sets
  spaCy's `max_length` to it. The adapter analyzes a longer text in
  overlapping windows of at most `window_length` characters, each starting 1,000
  characters before the previous one ended, and shifts each window's
  offsets back to the whole text. An email or name cut by one window's
  edge is whole in the next; the duplicate Findings this produces overlap
  and are merged by the domain's `merge_findings`. Windows ignore line
  breaks, so one huge line (a minified bundle) is handled like any other
  text. A text is never skipped.

### Dependencies

- `presidio-analyzer` and `spacy` at their latest releases that lock
  (verified on Python 3.14.2: presidio-analyzer 2.2.366, spaCy 3.8.18).
- `en_core_web_lg` 3.8.0 as a direct URL dependency on its GitHub release
  wheel, so `uv sync` installs it locally and in CI. It is about 400 MB;
  `setup-uv`'s cache keeps CI from downloading it every run.
- gitleaks stays a binary on the PATH (8.30.x, already installed locally
  and in CI).

## Tests

All in `tests/adapters/`, unmarked (they run by default), offline.
Secrets are assembled at runtime in the test, from a mixed-character
pattern such as `"ghp_" + "aB3dE6gH9k" * 3 + "mN2pQ5"`: gitleaks flags
that, but not a run of one repeated character, and no literal token is
ever committed. Not `AKIAIOSFODNN7EXAMPLE`: gitleaks deliberately ignores
AWS's documentation key.

gitleaks:

- a token on the second line comes back with offsets that slice out
  exactly the token (the column quirk);
- a token appearing twice gives two Findings;
- a token on a line ending in `# gitleaks:allow` is still found;
- a base64-encoded token on the second line gives one Finding spanning
  exactly that line;
- text with no secret gives no Findings;
- a binary path that does not exist raises `SecretScanFailed`.

Presidio:

- prose with a name and an email gives `PERSON` and `EMAIL` with offsets
  that slice out exactly the name and the email;
- the same text asked for `CODE_KINDS` gives no `PERSON`;
- a text longer than `window_length` with an email near its end finds that
  email at the right offset (a small `window_length` in the test, not a
  megabyte string);
- an email straddling a window edge is found whole, as one Finding.

The spaCy model loads once per test session (a session-scoped fixture).

Then all five checks (`make checks`).

## Left to the builder

- Exact test names and the helper that builds test tokens.
- Whether `SecretScanFailed` carries the exit code as a field or only in
  its message.
- Whether CI needs a cache step for the model wheel, or `setup-uv`'s
  default cache already covers it.

After approval, the plan's Task 4 is updated to match this spec
(`SCORE_THRESHOLD` 0.3, `window_length`, `SecretScanFailed`, the tests above).
