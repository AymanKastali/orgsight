# OrgSight domain language

Use these names in code, tests, docs and conversation. When a name here
changes, rename it in the code too.

## Ingestion

| Term | Meaning | Avoid |
| --- | --- | --- |
| **Source** | A kind of knowledge OrgSight reads: code, issue, pull request, review, commit, discussion, wiki, project item. | provider, integration |
| **Connector** | The adapter that reads one Source from GitHub and emits SourceDocuments. The only place GitHub's API shapes appear. | fetcher, crawler, loader |
| **SourceDocument** | One item from a Source in OrgSight's common shape: text, permalink, repo, author, timestamps and version (commit SHA or `updated_at`). | record, payload, doc |
| **SourceDocument ref** | The text that names one SourceDocument: `owner/name:path` for code, `owner/name#123` for an issue or pull request. Golden questions name their expected Evidence with it. | id, key |
| **Comment** | One comment on an issue or pull request, or a review summary with its verdict, with its author login and permalink. Bot comments are not read. | note, reply |
| **Review thread** | The review comments on one diff hunk of a pull request, kept with the hunk and its file path. | review comment chain |
| **Sync** | Bringing the index up to date with GitHub. A *webhook sync* handles one event; a *reconciliation sync* walks a Source to repair missed events. | crawl, refresh |
| **Sync cursor** | The per-Source position a reconciliation sync resumes from. Stored in Postgres. | checkpoint, offset |
| **Indexing job** | One unit of work on the Redis Stream, keyed by Source + item + version so reprocessing is idempotent. | task, message |
| **Redaction** | Replacing secrets and personal data in a SourceDocument before it is chunked, embedded or sent to an LLM. | scrubbing, sanitizing |
| **Finding** | One secret or piece of personal data located in a text, by kind and character span. Redaction replaces each with `[REDACTED:<kind>]`. | match, hit, detection |
| **Outline** | The line ranges of a file's sections: its top-level functions and classes for code, its heading sections for Markdown. Chunking cuts code there. | AST, parse tree, definitions |
| **Chunk** | A retrievable piece of a SourceDocument: a function or class for code, a comment thread for issues and PRs, a section for docs. | segment, split, passage |
| **Context header** | A short Claude Haiku–written note prepended to a Chunk that situates it in its SourceDocument (contextual retrieval). | enrichment text, prefix |
| **Summary** | A generated overview of a file, repo or service, indexed beside its Chunks for broad questions. | digest, abstract |

## Knowledge graph

| Term | Meaning | Avoid |
| --- | --- | --- |
| **Entity** | A node in the Neo4j graph: ProjectItem, Issue, Discussion, PullRequest, Commit, Person, Repo, File, Symbol, Service, Endpoint. | node object, item |
| **Link** | A typed edge between two Entities (`fixes`, `modifies`, `defines`, `calls`…). A *deterministic link* comes from structure (GitHub APIs, git, tree-sitter); an *inferred link* comes from an LLM reading prose. | relation, edge (in code) |
| **Symbol** | A function, class or module defined in a File, identified by its qualified name. | definition, function |
| **Endpoint** | An HTTP route or queue topic a Service exposes; calls to it link Services. | route, API |

## Answering

| Term | Meaning | Avoid |
| --- | --- | --- |
| **Question** | What a developer asks, with the asker's GitHub identity attached. | query (reserve for search calls), prompt |
| **Asker** | The developer asking. Retrieval returns only what the Asker can read on GitHub. | user, requester |
| **Route** | The category a Question is classified into (how a flow works, why code changed, ticket status, who knows X, what broke, where something lives). It picks the retrieval strategy. | intent, type |
| **Retrieval** | Finding Candidates for a Question: hybrid search in Qdrant plus graph traversal in Neo4j. | search (for the whole step), lookup |
| **Candidate** | A Chunk or Entity returned by Retrieval before reranking. | hit, result |
| **Rerank** | Reordering Candidates with Cohere Rerank and keeping the top ones as Evidence. | re-score |
| **Evidence** | The Candidates that go into the answer prompt. | context (ambiguous with context window) |
| **Live fact** | A volatile fact (ticket status, PR state) fetched from GitHub at answer time and stamped with its fetch time. Never served from the index. | real-time data |
| **Answer** | The typed response: text, Citations, confidence and follow-up questions. | response, completion |
| **Citation** | A link from a claim in an Answer to its Evidence: a permalink, issue, PR or commit. | reference, source link |
| **Feedback** | An Asker's rating of an Answer, stored in Postgres and fed into evals. | vote |

## Evaluation

| Term | Meaning | Avoid |
| --- | --- | --- |
| **Golden question** | A Question with a known good Answer and the Evidence that supports it. | test case, sample |
| **Golden set** | All golden questions, covering every Route. | dataset, benchmark |
| **Eval run** | Scoring the current pipeline on the Golden set: retrieval metrics (recall@k, MRR) and answer metrics (faithfulness, correctness via LLM-as-judge). | test run |
| **Baseline** | The Eval run every later change is compared against. | reference run |
