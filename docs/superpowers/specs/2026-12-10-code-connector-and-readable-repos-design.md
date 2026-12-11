# Code Connector and readable repos

Status: approved 2026-12-11

Phase 1, Task 7 of the
[plan](../plans/2026-12-07-phase-1-foundation-and-baseline.md). Terms are
defined in [CONTEXT.md](../../../CONTEXT.md).

## Intent

Tasks 2 to 6 built everything that happens to a SourceDocument after it is
read: Redaction, Chunking and the Outlines. Nothing reads one from GitHub
yet. This task adds the first two GitHub adapters:

- the **code Connector**, which turns a repo's default branch into one
  SourceDocument per file worth indexing;
- **readable repos**, which lists the repos the builder owns and says which
  Sources the token can read in each. `orgsight repos` (Task 13) prints it
  as the coverage table, and `orgsight index` walks it when no `--repo` is
  given.

Both implement ports that already exist in `orgsight.ingestion.connector`
(`Connector`, `ReadableRepos`). This task introduces no AI concept, so it
has no Explain step.

## Goals

- `GitHubCodeConnector.read(repo)` yields the indexed files of the default
  branch at one commit, each with that commit's SHA as its version and a
  permalink pinned to it.
- One archive download per repo, whatever the number of files
  (phase 1 spec: "downloaded as one archive per repo to spare the rate
  limit").
- `GitHubReadableRepos.list_repos()` returns every repo the token's user
  owns, forks left out, with the Sources the token can read.
- Tests run offline in the default `uv run pytest`.

## Non-goals

- Issues and pull requests (Task 8), and the GraphQL queries they need.
- Branches other than the default one, tags, and history.
- Incremental reads (only the files a push changed). The Indexer skips a
  SourceDocument whose version is unchanged (Task 10); webhooks arrive in
  phase 5.
- A GitHub App. Phase 1 uses the builder's fine-grained token
  ([ADR 0023](../../adr/0023-index-the-builders-own-repos.md)).
- Tuning the file rules. They are measured on the first real index
  (Task 16).

## Anti-goals (failure even if the tests pass)

- The token, or a download URL that carries its own credential, appearing
  in an exception message, a traceback or a log line.
- `index` stopping on a real repo because of one odd file: an empty repo, a
  symbolic link, a binary file with a `.py` name, a path with a space.
- A file from the archive being written to disk or its path being trusted
  as a place on this machine.
- A fixture or test that names one of the builder's private repos.
- A SourceDocument whose permalink opens a different commit than the text
  it holds.

## Design (Claude's calls, for the builder to check)

### Files

```text
src/orgsight/
├── ingestion/connector.py             + SourceReadFailed
└── adapters/
    ├── github_client.py               github_client(token), the one place a client is built
    ├── github_read_failure.py         githubkit's errors → SourceReadFailed
    ├── github_code_connector.py       GitHubCodeConnector, code_documents_from_archive
    ├── indexed_code_files.py          which paths are worth indexing
    └── github_readable_repos.py       GitHubReadableRepos
```

The plan puts the file rules inside `github_code_connector.py`. They are a
separate reason to change (Task 16 will tune them) and are tested on their
own, so they get their own module.

### `github_client(token)`

`githubkit` 0.17.1, the version the stack table already names. Checked on
Python 3.14 against the public repo `pallets/markupsafe`.

- A request timeout is set. githubkit's default is no timeout, and a hung
  connection would block `index` for ever.
- githubkit's default retry is kept for a 5xx (three tries) and changed for
  a rate limit. By default it sleeps until the limit resets, which can be
  an hour, and `index` would look hung. Instead it retries once when the
  wait GitHub asks for is at most a minute (the secondary limit); a longer
  wait is not slept through and becomes `SourceReadFailed` saying when the
  limit resets.
- githubkit logs a warning with the request URL each time it retries. For a
  private repo the archive URL GitHub redirects to carries a short-lived
  credential of its own, so those warnings are silenced: the `githubkit`
  logger is set to report errors only. `httpx`, which githubkit sends
  requests with, logs every request URL at the info level; its logger is
  set to report warnings only. That level is shared by the Ollama, Qdrant
  and Anthropic clients, which lose only their per-request info lines.
- The token is required (`token: str`). Reading a public repo without one
  is only done by hand, in the observation below, with a client built
  there.
- It takes one more, optional argument: the transport, which is how
  requests are sent. The default is the network; the tests pass a fake
  one, so they exercise the real timeout, retry and logging settings.

### `SourceReadFailed`

The plan's Review Focus 1 is "a Connector fails halfway (rate limit,
network, permission)", and the Indexer (Task 10) must tell that failure from
a bug. So the port gets one exception, in `ingestion/connector.py`:
`SourceReadFailed`. Every GitHub adapter raises it, and nothing else, when
GitHub cannot be read.

Its message names the repo, the Source and the cause in our own words (the
HTTP status, "timed out", "network error"). It never holds a URL, a header
or a response body. githubkit's exception keeps the request, whose headers
hold the token, so `SourceReadFailed` is raised after the `except` block
has ended: both its `__cause__` and its `__context__` are empty.
`from None` alone would only hide the original from the traceback. The
same strict rule was applied to gitleaks in Task 4.

It covers every way GitHub's answer can be unusable, not only HTTP errors:
a timeout, a network error, a response githubkit cannot parse, and an
archive that is not a readable gzip-compressed tar (cut short, corrupt).
`code_documents_from_archive` raises it for the last case. Anything else
that escapes an adapter is a bug.

### `GitHubCodeConnector`

`source = Source.CODE`. `read(repo)`:

1. Asks for the newest commit of the default branch (`list_commits` with
   one result per page; no branch name is needed). GitHub answers 409 for a
   repo with no commit: the Connector then yields nothing.
2. Downloads the archive **of that SHA**, not of the branch, so a push
   between the two calls cannot make the text and the version disagree.
3. Yields `code_documents_from_archive(repo, sha, archive)`.

Two calls per repo. The archive is held in memory: the builder's repos are
small (`pallets/markupsafe` is 104 KB compressed).

### `code_documents_from_archive(repo, sha, archive)`

A pure function over the archive's bytes (gzip-compressed tar). For each
member, in archive order:

- The first folder of every path (`owner-name-<short sha>/`) is dropped; the
  rest is the path in the repo.
- Only regular files are read. Folders, symbolic links and anything else
  are skipped, so a link can never make OrgSight read a file it was not
  given.
- The size in the member's header is checked before any byte is read, so an
  oversized file costs nothing.
- Nothing is extracted to disk.
- The whole archive is decompressed first, which checks its checksum.
  Python's `tarfile` alone stops at a damaged header in the middle of an
  archive without an error (checked: one flipped byte gave 36,000 of
  700,000 bytes). A shorter list of SourceDocuments would make the Indexer
  delete the missing files, so a damaged archive must fail the read.

A file that passes the rules below becomes:

| Field | Value |
| --- | --- |
| `ref` | `owner/name:path` |
| `source`, `state` | `CODE`, `CURRENT` |
| `title` | the path |
| `version` | the commit SHA |
| `permalink` | `https://github.com/{repo}/blob/{sha}/{path}`, the path percent-encoded except for `/` |
| `author_login`, `created_at`, `updated_at` | `None` (a file has no single author or date) |
| `body` | the file's text |

### Which files are indexed (`indexed_code_files.py`)

A path is indexed when all of these hold. Names are compared without regard
to case, reusing `file_extension` from Task 6.

| Rule | Value |
| --- | --- |
| Its type is one we chunk | `.py .go .js .jsx .ts .tsx .md .yaml .yml`, or a file named `Dockerfile` or `Dockerfile.<anything>` |
| No folder in its path is vendored or built | `vendor node_modules dist build third_party .git`, at any depth |
| It is not generated or a lock file | `*_pb2.py`, `*.pb.go`, `*.min.js`, `*.generated.*`, `pnpm-lock.yaml` |
| It is not very large | at most 200,000 bytes |
| It is text | decodes as UTF-8 and holds no NUL character |
| It is not blank | holds at least one character that is not white space |

The first four rows are the plan's. The last two are added:

- **NUL.** A binary file can be valid UTF-8 by accident; a NUL character is
  the usual sign that it is not text (git uses the same sign).
- **Blank.** An empty `__init__.py` gives no Chunk. Left in, it would count
  as a SourceDocument in the index report and inflate it.

Other lock files (`uv.lock`, `package-lock.json`, `go.sum`) are already out
because of their type.

The rules answer yes or no. Why a file was skipped is not reported, and the
index report gets no skip counts: the observation below and Task 16 look at
skipped files with a throwaway script.

### `GitHubReadableRepos`

`list_repos()`:

1. Pages through the repos of the token's user with `affiliation=owner`,
   100 per page, and leaves out forks. Archived repos stay: their code and
   issues are still knowledge.
2. For each repo, asks one cheap question per Source, each for a single
   item:

| Source | Question | Readable when |
| --- | --- | --- |
| `CODE` | newest commit | 200, or 409 (an empty repo can be read; it holds nothing) |
| `ISSUE` | newest issue | 200, or 410 (issues are turned off; nothing to read) |
| `PULL_REQUEST` | newest pull request | 200 |

A 403 or 404 means the token cannot read that Source: it is left out of
`readable_sources`. Any other answer (401, a rate limit that outlasts the
retry, 5xx, a timeout) raises `SourceReadFailed`: reporting "not readable"
for a network fault would send the builder to fix a token that is fine.

The probes are asked instead of trusting the `permissions` field of the
repo list, because that field describes the user, not what a fine-grained
token was granted.

Three calls per repo: about 90 for the builder's 30 repos, of the 5,000 an
hour a token gets.

### Known and accepted

- An archive is held in memory whole. A repo of several hundred megabytes
  would need streaming to a temporary file; none of the builder's repos is
  near that.
- `build` and `dist` are skipped at any depth, so a real package named
  `build` is not indexed. Task 16 shows whether that happens.
- Git submodules are empty folders in the archive, and Git LFS files are
  short pointer texts. Neither is followed.
- A file that starts with a byte order mark keeps it in its body. The
  Markdown Outline already handles it (Task 6).
- **Not checked without a real token:** that a fine-grained token lacking
  the Issues permission gets a 403 on the issue probe of a private repo,
  and that the repo list holds every repo the token covers. Both were
  checked only on a public repo, where every probe answers 200. Task 16's
  coverage run (`orgsight repos` against the builder's 30 repos) is the
  check; a surprise there is fixed there.

## Tests

In `tests/adapters/`, unmarked, offline.

`indexed_code_files`: one test per row of the rules table, each with a path
that passes and one that does not (`src/app.py` and `logo.png`;
`web/node_modules/x.js`; `api_pb2.py`; `Dockerfile.dev`; `README.MD`).

`code_documents_from_archive`, with archives built in the test by `tarfile`
in memory under GitHub's `owner-name-sha/` top folder:

- One SourceDocument per indexed file, in archive order, with the top
  folder gone from its path.
- The version is the SHA and the permalink pins it.
- A path with a space and a `#` gives a permalink that is a valid URL.
- A symbolic link named `notes.md` is skipped.
- A file over the size limit is skipped; one exactly at the limit is read.
- A file that is not UTF-8, one holding a NUL, and a blank one are skipped.
- An archive with no indexed file gives no SourceDocument.

`GitHubCodeConnector` and `GitHubReadableRepos` run against a real githubkit
client whose transport is `httpx.MockTransport` (githubkit accepts one), so
githubkit's own parsing and errors are exercised with no network.

- The Connector downloads the archive of the SHA the first call returned.
- A repo with no commit (409) yields nothing.
- A 404, a 500 and a timeout each raise `SourceReadFailed`, and neither its
  message nor its chain holds the token or a URL.
- Forks are left out of the repo list; a second page is read.
- A 403 on one probe removes only that Source; a 409 on the code probe and
  a 410 on the issue probe count as readable.
- A 500 on a probe raises `SourceReadFailed`.
- A rate limit asking for a short wait is retried once; one asking for a
  long wait raises `SourceReadFailed` without sleeping.
- Building a client and retrying a request log nothing that holds a URL.

githubkit validates responses against GitHub's full schema, so a
hand-trimmed repo list fails to parse (checked). The canned responses are
recorded from public endpoints and kept whole in `tests/fixtures/github/`.
No fixture comes from the builder's account.

- The repo list is recorded from `GET /users/pallets/repos`, the public
  twin of the `GET /user/repos` the adapter calls, and the fake transport
  serves it at `/user/repos`. Checked: githubkit parses that recording as
  the answer of the authenticated endpoint.
- Values may be edited, never the shape: one repo's `fork` is set to
  `true`, and the second page is the same recording with other names. The
  test says so.
- Error answers (403, 404, 409, 410, 500) are a status and GitHub's short
  `{"message": …}` body, written in the test.

To observe once the tests pass (not a committed test): read
`pallets/markupsafe` with the real Connector, given a client built without
a token, and list which files were indexed and which were skipped. Open two
permalinks and confirm each shows the text of its SourceDocument.

Then all five checks (`make checks`) and the `clean-code-reviewer` agent on
the `src/` diff.

## Left to the builder

- Exact test names, sample paths, the timeout's value and how the wait in
  the retry test is kept from really sleeping.
- Whether the file rules are one predicate or a small value object.
- The wording of `SourceReadFailed`'s messages, within the rule above.
- Whether `SourceReadFailed` carries the repo and Source as fields or only
  in its message.

After approval, the plan's Task 7 is updated to match this spec (the two
extra modules, `SourceReadFailed`, the fixtures) and `githubkit` joins the
dependencies with `uv add`.
