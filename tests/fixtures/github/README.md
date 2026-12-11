# GitHub fixtures

Answers recorded from GitHub's public API on 2026-12-11. The REST files are kept
whole, because githubkit rejects a payload missing a field it expects; githubkit
does not check GraphQL answers, so the GraphQL files are trimmed to the items the
tests use.

| File | Recorded from | Edited |
| --- | --- | --- |
| `commits_page.json` | `GET /repos/pallets/markupsafe/commits?per_page=1` | Values that describe a person, never the shape: `commit.author` and `commit.committer` are `A Committer <committer@example.com>`; `commit.message` is `A commit`; `commit.verification` is unsigned with null `signature`, `payload` and `verified_at`; the top-level `author` and `committer` are null. |
| `repos_page.json` | `GET /users/pallets/repos?per_page=2` | Nothing. |
| `issues_page.json` | `ISSUES.text` (`github_graphql_queries.py`) for `pallets/markupsafe`, first page of 50, oldest first, through `gh api graphql` | Trimmed to issues #1, #5, #18 and #56 (indexes 0 to 3; #56 has no comment); the page's `pageInfo` is kept. Every person's `login` is `a-maintainer` (the two maintainers who commented) or `a-contributor`, never a bot's. In free text, #56's body links the repo's old home under a maintainer's account; that account's name in the URL is `a-maintainer`; other text and URLs are as recorded. All four issues are closed and none has a bot or a deleted author: tests that need otherwise edit a deep copy. |
| `pull_requests_page.json` | `PULL_REQUESTS.text` for `pallets/markupsafe`, through `gh api graphql -F query=@pull_requests.graphql -f owner=pallets -f name=markupsafe -f cursor=<cursor>`: the 16th page of 20, oldest first, read with `$cursor` = `Y3Vyc29yOnYyOpK0MjAyNC0wMS0xOVQyMzo0Mjo1NFrOZJtm5w==` (see below) | Trimmed to pull requests #418 (merged; one review thread of three comments; three reviews with empty bodies), #420 (closed, unmerged, by `dependabot`, a `Bot`) and #438 (open; eight comments; five reviews, the third with a body; three review threads), indexes 0 to 2; the page's `pageInfo` is kept. #420's body, Dependabot's release notes naming many people, is cut to its first line, `Bumps the github-actions group with 5 updates:`. Every person's `login` is `a-maintainer` (the maintainer) or `a-contributor` (everyone else); `dependabot` stays. In free text, the three @-mentions of people are `@a-maintainer` or `@a-contributor` by the same rule; other text and URLs are as recorded. The page's only closed, unmerged pull requests are bots', so a test that needs a person's closed one edits a deep copy. |

Tests that need another value (a fork, an archived repo) replace it in the
test, in the open.

### Finding the pull request page

The first page holds the oldest pull requests, with no review, review thread or
bot's pull request. On 2026-12-11 the pages were walked with the same query,
each passing the previous page's `endCursor` as `$cursor`, until the page that
holds #438 (a review with a body and three review threads): page 16, holding
#418 to #439. The cursor passed for it is the 15th page's `endCursor`, given
above.

The page was recorded again on 2026-12-11, with the same cursor, after `state`
was added to the review thread comments' fields. Apart from the new field, the
answer was the same as the first recording. Every recorded thread comment has
`state: SUBMITTED`, so the tests set `PENDING` on a deep copy.
