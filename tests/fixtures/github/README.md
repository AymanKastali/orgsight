# GitHub fixtures

Answers recorded from GitHub's public API on 2026-12-11. The REST files are kept
whole, because githubkit rejects a payload missing a field it expects; githubkit
does not check GraphQL answers, so the GraphQL files are trimmed to the items the
tests use.

| File | Recorded from | Edited |
| --- | --- | --- |
| `commits_page.json` | `GET /repos/pallets/markupsafe/commits?per_page=1` | Values that describe a person, never the shape: `commit.author` and `commit.committer` are `A Committer <committer@example.com>`; `commit.message` is `A commit`; `commit.verification` is unsigned with null `signature`, `payload` and `verified_at`; the top-level `author` and `committer` are null. |
| `repos_page.json` | `GET /users/pallets/repos?per_page=2` | Nothing. |
| `issues_page.json` | `ISSUES_QUERY` (`github_graphql_queries.py`) for `pallets/markupsafe`, first page of 50, oldest first, through `gh api graphql` | Trimmed to issues #1, #5, #18 and #56 (indexes 0 to 3; #56 has no comment); the page's `pageInfo` is kept. Every person's `login` is `a-maintainer` (the two maintainers who commented) or `a-contributor`, never a bot's; text and URLs are as recorded. All four issues are closed and none has a bot or a deleted author: tests that need otherwise edit a deep copy. |
| `pull_requests_page.json` | `PULL_REQUESTS_QUERY` for `pallets/markupsafe`, first page of 20, oldest first, through `gh api graphql` | Trimmed to pull requests #2 (closed, unmerged), #3 (merged), #7 (closed, 5 comments) and #20 (merged, 2 comments), indexes 0 to 3; logins replaced as for the issues. The first page has no review, no review thread and no bot's pull request, and paging further was not done: tests that need them build them on a deep copy, in the open. |

Tests that need another value (a fork, an archived repo) replace it in the
test, in the open.
