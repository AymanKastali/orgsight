# Issue and pull request Connectors

Status: approved 2026-12-11

Phase 1, Task 8 of the
[plan](../plans/2026-12-07-phase-1-foundation-and-baseline.md). Terms are
defined in [CONTEXT.md](../../../CONTEXT.md). Builds on the
[code Connector spec](2026-12-10-code-connector-and-readable-repos-design.md)
(Task 7), whose client, failure rules and test fake it reuses.

## Intent

Code says what the system does; issues and pull requests say why. The
questions only they can answer are "why was this built this way", "what
was decided", "what did the reviewer object to". These two Connectors read
that discussion into SourceDocuments, so Chunking (Task 5) can cut it and
Retrieval can find it.

What comparable tools read was checked before deciding (2026-12-11):
Glean reads issues with comments, and PRs with reviews, review comments,
changed files and diffs. Unblocked reads PRs, issues and discussions, and
links each to the code it touches. Microsoft's PR connector leaves out
inline review comments and diffs, and is criticised for it. Copilot and
Cody index only code. The common ground of the tools that do this well is
the discussion: description, comments, inline review threads. OrgSight
keeps all of that and drops the diff, which the code Connector already
holds.

This task introduces no AI concept, so it has no Explain step.

## Goals

- `GitHubIssueConnector.read(repo)` yields one SourceDocument per issue of
  the repo, open and closed: title, body, and every non-bot comment in
  order.
- `GitHubPullRequestConnector.read(repo)` yields one SourceDocument per
  pull request, open, closed and merged: title, description, every non-bot
  general comment and review summary in order, and every review thread
  with its file path and diff hunk.
- Nothing is silently cut: an issue with 300 comments yields all 300.
- Tests run offline in the default `uv run pytest`.

## Non-goals

- Links between items: the issues a PR closes, the files a PR changed,
  cross-references. They feed the phase 3 graph and arrive with it
  (Claude's call: Unblocked shows the value, but nothing in phase 1 uses
  them).
- The PR diff and the commits of a PR.
- Labels, milestones, assignees, reactions, issue state reasons
  (`NOT_PLANNED`), resolved or outdated marks on review threads.
- Incremental reads. Every run reads every issue and PR (the builder's
  call); the Indexer skips a SourceDocument whose version is unchanged
  (Task 10).
- Discussions and Projects items (phase 3).

## Anti-goals (failure even if the tests pass)

- The token, or anything GitHub echoed from the request, in an exception
  message, a traceback or a log line.
- A GraphQL failure reported as something it is not (today `ask_github`
  would call it a "network error").
- A long thread silently cut at the first page of comments.
- A pending review (a draft only the token's user can see) being indexed.
- A fixture or test that names one of the builder's private repos.

## Design (Claude's calls unless marked as the builder's)

### What is read

| SourceDocument field | Issue | Pull request |
| --- | --- | --- |
| ref | `owner/name#number` | `owner/name#number` |
| title, permalink | `title`, `url` | `title`, `url` |
| author login | `author.login`; none for a deleted user | same |
| created, updated | `createdAt`, `updatedAt` | same |
| version | `updatedAt` | `updatedAt` |
| state | `OPEN`, `CLOSED` | `OPEN`, `CLOSED`, `MERGED` |
| body | `body` (empty string when none) | `body` |
| comments | issue comments | general comments and review summaries, merged by `createdAt` |
| review threads | none | every thread: `path`, the first comment's `diffHunk`, its comments |

GraphQL's `repository.issues` holds only issues (REST mixes PRs in), so no
filtering is needed. Items are read ordered by `CREATED_AT` ascending, so a
cursor is not disturbed by an item updated during the read.

### Bots (the builder's call)

Anything a bot wrote is skipped: a comment, a review, a review thread
comment, and the issue or PR itself (a Dependabot PR yields no
SourceDocument). An author is a bot when its `__typename` is `Bot` or its
login ends in `[bot]`; GraphQL gives `dependabot` with `__typename: Bot`,
REST gives `dependabot[bot]`, and the rule covers both. A review thread
whose every comment is a bot's is dropped, since a `ReviewThread` must hold
a comment.

A comment by a deleted user (`author: null`) is kept, with the login
`ghost`, the name GitHub shows for it.

### Review summaries (Claude's call)

The text a reviewer writes when submitting a review ("Changes requested:
this leaks the token into logs") is a "why" the plan left out. It is read,
with these rules:

- A review with an empty body is skipped: it is only the envelope of
  inline comments, which the review threads already hold.
- A `PENDING` review is skipped (see anti-goals).
- A pending review's inline comments are skipped too (`state: PENDING` on the thread
  comment).
- `Comment` gains an optional verdict, `ReviewVerdict` (`APPROVED`,
  `CHANGES_REQUESTED`, `COMMENTED`), `None` for a plain comment. A
  `DISMISSED` review keeps its text with the verdict `COMMENTED`: the
  verdict was withdrawn, the reasoning was not.
- Chunking writes the verdict where it writes "commented" today:
  `alice requested changes:`, `bob approved:`. This is the only change to
  Task 5's code, with its own test.
- CONTEXT.md's **Comment** entry gains the review summary.

### Reading through GraphQL

One query per Connector reads a page of items with their nested
connections (comments, and for PRs reviews, review threads, and each
thread's comments). Each request goes through `ask_github`, so every
failure is a `SourceReadFailed`. The outer page is walked with
githubkit's `graphql.paginate` (checked: it follows the first `pageInfo`
it finds under `repository`).

**Nothing is cut.** Each nested connection asks for its `pageInfo`. When
one has more, the Connector reads the rest with a follow-up query by node
id (`node(id: $id) { ... on Issue { comments(first: 100, after: $cursor) } }`
and the same for a PR's comments, reviews, review threads, and a thread's
comments), before converting the item. One follow-up shape serves every
connection: the connection name and the node type are its only variables.
On the builder's repos a follow-up should almost never run; it exists so
that a long thread is complete rather than quietly short.

**Page sizes.** GitHub refuses a query whose nested `first:` values
multiply past 500,000 nodes, and times out a heavy query at 10 seconds.
Issues: 50 per page, 100 comments each (5,000 nodes). Pull requests: 20
per page, 50 comments, 20 reviews, 30 threads, 20 comments per thread
(about 14,000 nodes). The builder may change these numbers; the fixture
recording prints the query's `rateLimit { cost }` so the choice is seen.
`rateLimit` goes only into the recording command's copy of the query, never
into the Connectors' queries: githubkit's paginator looks for `pageInfo`
only under the first field of the answer, so a `rateLimit` field placed
first would break paging.

**Pure conversion.** `issue_document(repo, issue)` and
`pull_request_document(repo, pull_request)` take one complete item (its
connections already followed) as GraphQL returns it, and return a
SourceDocument, or `None` for a bot's item. They hold every rule above and
are where most tests point. This replaces the plan's
`*_documents_from_page`: follow-ups make a page an incomplete thing to
convert.

### Failures

`ask_github` gains one case. githubkit raises `GraphQLFailed` (a
`GitHubException`) when GitHub answers 200 with an `errors` list; it is
caught before the generic `GitHubException` and reported as
`"<subject>: GitHub refused the query (NOT_FOUND)"`, listing only the
errors' `type` codes. Their `message` texts are not used: they can echo the
query's values.

githubkit's paginator raises `GraphQLMissingPageInfo` and
`GraphQLMissingCursorChange`, also `GitHubException`s, when an answer
cannot be paged. They are caught in the same new case and reported as
`"<subject>: GitHub's answer could not be paged"`, not as a network error.
`paginate` is lazy, so each page fetch goes through `ask_github` on its
own, not only the call that builds the iterator.

A GraphQL rate limit arrives as a 200 with an `errors` entry; githubkit
turns it into `PrimaryRateLimitExceeded`, a `RateLimitExceeded`, which
`ask_github` already reports. githubkit raises it while parsing the
answer, after the request has returned, so the client's retry never sees
it (checked in githubkit's source): the read fails with the reset time.
Accepted for phase 1; the builder's repos are far below the hourly limit.

A failure in the middle of a repo raises after earlier SourceDocuments were
yielded. What the Indexer does with a half-read repo is Task 10's.

### Files

- `src/orgsight/adapters/github_graphql_queries.py`: the query texts.
- `src/orgsight/adapters/github_issue_connector.py`,
  `src/orgsight/adapters/github_pull_request_connector.py`.
- Shared by both (bot rule, author login, follow-up reading): one module,
  named by the builder.
- `src/orgsight/adapters/github_read_failure.py`: the `GraphQLFailed` case.
- `src/orgsight/ingestion/source_document.py`: `ReviewVerdict` and
  `Comment.verdict`.
- `src/orgsight/ingestion/chunking.py`: the verdict wording.

## Tests

In `tests/adapters/` (and one in `tests/ingestion/test_chunking.py`),
unmarked, offline.

Fixtures are recorded from `pallets/markupsafe` with `gh api graphql`, from
the same query texts the Connectors use, and kept in
`tests/fixtures/github/`: one issues page, one PR page. githubkit does not
validate GraphQL answers against a schema, so items may be trimmed; values
may be edited, never the shape, and each test that relies on an edit says
so (a bot comment added, a review set to `PENDING`, a `hasNextPage` set to
true).

Conversion:

- An issue holds its title, body, and comments in order, with permalinks.
- Bot comments are skipped, by `__typename` and by the `[bot]` suffix.
- A bot's issue, and a bot's PR, give no SourceDocument.
- A deleted user's comment is kept as `ghost`.
- A merged PR has state `MERGED`; a closed unmerged one `CLOSED`.
- A review thread keeps its path, diff hunk and comments; a thread of only
  bot comments is dropped.
- A review summary sits among the comments by time, with its verdict; an
  empty-bodied review and a pending review are skipped; a dismissed one
  is `COMMENTED`.

Connectors, against `FakeGitHub` (every GraphQL request goes to
`/graphql`, so answers are given in turn and the test reads the request
bodies):

- A second page of items is read.
- An item whose comments have a next page gets them from the follow-up,
  and its SourceDocument holds both pages.
- A `GraphQLFailed` raises `SourceReadFailed` naming the error type, with
  no token, URL or GitHub message in it.
- A 502 and a timeout raise `SourceReadFailed`.
- A GraphQL rate limit (a 200 with a `RATE_LIMITED` error) raises
  `SourceReadFailed` with its reset time, without waiting.
- An answer missing its `pageInfo` raises `SourceReadFailed` saying it
  could not be paged.

Chunking: a review summary reads `alice requested changes:`.

To observe once the tests pass (not a committed test): read
`pallets/markupsafe` with both real Connectors, print counts (items, bot
items skipped, comments, review summaries, review threads, follow-ups
run), and open three permalinks to check each shows its text.

Then all five checks (`make checks`) and the `clean-code-reviewer` agent on
the `src/` diff.

## Left to the builder

- Test names, the shared module's name, page sizes within the node limit.
- How the follow-up query is parameterised (one text with the connection
  spliced in, or one text per connection), within "one shape".
- Whether the merge of comments and review summaries by time lives in the
  pure conversion or a small helper.

After approval, the plan's Task 8 is updated to match this spec (the
conversion functions, the follow-ups, the `ask_github` case, the
`ReviewVerdict` change, the fixtures).
