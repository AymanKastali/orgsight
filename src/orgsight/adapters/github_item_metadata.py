"""The metadata of an issue or pull request, from the fields GitHub's GraphQL gives both."""

from datetime import datetime
from typing import Any

from orgsight.ingestion.source_document import (
    DocumentMetadata,
    DocumentState,
    Repo,
    Source,
    SourceDocumentRef,
)


def item_metadata(repo: Repo, item: dict[str, Any], source: Source) -> DocumentMetadata:
    """`item` is an issue or pull request node of `repo`; its version is when it last changed."""
    author = item["author"]
    return DocumentMetadata(
        ref=SourceDocumentRef(repo, number=item["number"]),
        source=source,
        title=item["title"],
        permalink=item["url"],
        author_login=None if author is None else author["login"],
        created_at=datetime.fromisoformat(item["createdAt"]),
        updated_at=datetime.fromisoformat(item["updatedAt"]),
        version=item["updatedAt"],
        state=DocumentState(item["state"].lower()),
    )
