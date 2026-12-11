# GitHub fixtures

Answers recorded from GitHub's public REST API on 2026-12-11, with no token.
Each file is kept whole, because githubkit rejects a payload missing a field it
expects.

| File | Recorded from | Edited |
| --- | --- | --- |
| `commits_page.json` | `GET /repos/pallets/markupsafe/commits?per_page=1` | Values that describe a person, never the shape: `commit.author` and `commit.committer` are `A Committer <committer@example.com>`; `commit.message` is `A commit`; `commit.verification` is unsigned with null `signature`, `payload` and `verified_at`; the top-level `author` and `committer` are null. |
| `repos_page.json` | `GET /users/pallets/repos?per_page=2` | Nothing. |

Tests that need another value (a fork, an archived repo) replace it in the
test, in the open.
